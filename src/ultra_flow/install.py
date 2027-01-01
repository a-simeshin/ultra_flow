"""Install flat runtime adapters from the wheel, preserving unrelated settings."""

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

from ultra_flow import render, runtimes

MANIFEST = "ultra_flow-manifest.json"


def add(parser):
    parser.add_argument("runtime", choices=["qwen-code"])
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--global", dest="local", action="store_false")
    scope.add_argument("--local", action="store_true")
    parser.set_defaults(local=False)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")


def destination(runtime, project, local):
    if local:
        return Path(project) / runtime["local_dir"]
    return Path(os.environ.get(runtime["config_env"]) or runtime["config_dir"]).expanduser()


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


def plan(runtime, root, force):
    source = render.adapters_dir() / runtime
    manifest = root / MANIFEST
    previous = json.loads(manifest.read_bytes()) if manifest.exists() else {}
    if not (source / "settings.json").is_file():
        raise ValueError(f"missing packaged adapter for {runtime}")
    files = {}
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(source).as_posix()
        target = root / rel
        if not target.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"{target} points outside the installation directory")
        data = path.read_bytes()
        old = target.read_bytes() if target.exists() else None
        if old is not None and old != data:
            if rel == "settings.json":
                data = merge_settings(old, data)
            elif not force and digest(old) != previous.get(rel):
                raise ValueError(f"{target} has local edits, use --force to replace it")
        files[rel] = data
    files[MANIFEST] = render.dump({rel: digest(data) for rel, data in files.items()}).encode()
    return files


def run(args):
    root = destination(runtimes.load(args.runtime), args.project, args.local)
    try:
        for rel, data in plan(args.runtime, root, args.force).items():
            target = root / rel
            print(target)
            if not args.dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=target.parent, delete_on_close=False) as f:
                    f.write(data)
                    f.close()
                    Path(f.name).replace(target)
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        print(f"uf install: {exc}", file=sys.stderr)
        return 1
    return 0
