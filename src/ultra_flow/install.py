"""Install runtime adapters from the wheel, preserving unrelated settings."""

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

from ultra_flow import config, render, runtimes

MANIFEST = "ultra_flow-manifest.json"


def add(parser):
    parser.add_argument("runtime", choices=["codex", "hermes", "opencode", "qwen-code"])
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--global", dest="local", action="store_false")
    scope.add_argument("--local", action="store_true")
    parser.set_defaults(local=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")


def destination(runtime, project, local):
    if local:
        return Path(project) / runtime["local_dir"]
    base = os.environ.get(runtime["config_env"])
    if runtime["id"] == "opencode" and base:
        return Path(base).expanduser() / "opencode"
    return Path(base or runtime["config_dir"]).expanduser()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def merge_settings(old, data):
    settings = json.loads(old)
    hooks = settings.setdefault("hooks", {})
    for event, groups in json.loads(data)["hooks"].items():
        existing = hooks.setdefault(event, [])
        for group in groups:
            if group not in existing:
                existing.append(group)
    return render.dump(settings).encode()


def codex_shell(data, shell):
    hooks = json.loads(data)
    for groups in hooks["hooks"].values():
        for group in groups:
            for handler in group["hooks"]:
                if shell == "bash":
                    handler["commandWindows"] = f'bash -c "{handler["command"]}"'
                elif shell == "powershell":
                    command = handler.get("commandWindows", handler["command"])
                    handler["command"] = f"pwsh -NoProfile -Command '{command}'"
    return render.dump(hooks).encode()


def plan(runtime, root, force, *, shell=None):
    source = render.adapters_dir() / runtime
    manifest = root / MANIFEST
    if root.is_symlink() or manifest.is_symlink():
        raise ValueError(f"refusing to install through a link in {root}")
    try:
        previous = json.loads(manifest.read_bytes()) if manifest.exists() else {}
    except ValueError as exc:
        raise ValueError(f"cannot read {manifest}: {exc}") from exc
    if not isinstance(previous, dict):
        raise TypeError(f"{manifest}: expected a file-to-hash mapping")
    artifacts = runtimes.load(runtime).get("artifacts", {})
    settings = artifacts.get("hooks", "settings.json")
    if not (source / settings).is_file():
        raise ValueError(f"missing packaged adapter for {runtime}")
    files = {}
    conflicts = {}
    directory = Path(artifacts.get("directory", ""))
    packaged = {(directory / path.relative_to(source)).as_posix(): path.read_bytes()
                for path in sorted(source.rglob("*")) if path.is_file() and "__pycache__" not in path.parts}
    if runtime == "hermes":
        # Hermes has a separate interpreter. Import the package that performed this install.
        packaged[(directory / "core-path").as_posix()] = str(Path(__file__).resolve().parents[1]).encode()
    for rel, data in packaged.items():
        target = root / rel
        if target.is_symlink() or not target.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"{target} points outside the installation directory")
        if rel == "hooks.json" and shell:
            data = codex_shell(data, shell)
        old = target.read_bytes() if target.exists() else None
        if old is not None and old != data:
            if rel == "settings.json":
                data = merge_settings(old, data)
            elif not force and digest(old) != previous.get(rel):
                if runtime not in ("codex", "hermes", "opencode"):
                    raise ValueError(f"{target} has local edits, use --force to replace it")
                new = target.with_name(target.name + ".new")
                if new.is_symlink() or (new.exists() and new.read_bytes() != data):
                    raise ValueError(f"refusing to overwrite {new}")
                conflicts[rel + ".new"] = data
        files[rel] = data
    if conflicts:
        return conflicts  # Preserve the installed tree and its manifest until the user resolves edits.
    files[MANIFEST] = render.dump({rel: digest(data) for rel, data in files.items()}).encode()
    return files


def run(args):
    local = args.local if args.local is not None else args.runtime in ("codex", "hermes")
    root = destination(runtimes.load(args.runtime), args.project, local)
    try:
        shell = None
        if args.runtime == "codex":
            state = Path(args.project) / ".ultra_flow" if local else None
            shell = config.load(state).get("shell", (None,))[0]
        files = plan(args.runtime, root, args.force, shell=shell)
        for rel, data in files.items():
            target = root / rel
            print(target)
            if not args.dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=target.parent, delete_on_close=False) as f:
                    f.write(data)
                    f.close()
                    Path(f.name).replace(target)
        if MANIFEST not in files:
            raise ValueError("preserving local edits. Review the .new files before using --force")
        if args.runtime == "codex":
            print("Trust the project and review new or changed hooks with /hooks in Codex.", file=sys.stderr)
        if args.runtime == "hermes":
            print("Enable ultra_flow in plugins.enabled in your Hermes config.yaml.", file=sys.stderr)
            if local:
                print(f"Use HERMES_HOME={root.resolve()} for gateway chat. Keep this private profile out of git.", file=sys.stderr)
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        print(f"uf install: {exc}", file=sys.stderr)
        return 1
    return 0
