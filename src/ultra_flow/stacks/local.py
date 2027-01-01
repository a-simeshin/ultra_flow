"""Project stack fixtures, eligibility for block mode and promotion to a pack."""

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

from ultra_flow import config, packs, providers, state
from ultra_flow.project import Project
from ultra_flow.run import run_project_command
from ultra_flow.stacks import _read, check_stack, load, merge
from ultra_flow.stacks.detect import pack_catalog, project_layers


def export(directory: Path, name: str, out: Path) -> None:
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.+!-]*", name):
        raise ValueError(f"invalid stack name: {name!r}")
    root = directory / "stacks" / name
    if root.is_symlink() or out.resolve().is_relative_to(root.resolve()) or (root / "pack.toml").exists():
        raise ValueError(f"expected a project stack and a separate output directory: {root}")
    packs.tree_hash(root)  # Reject symlinks and special files before copying.
    stack = _read(root / "stack.toml")
    if errors := check_stack(stack, root, project=True):
        raise ValueError(", ".join(errors))
    manifest = f'name = "{name}"\nversion = "0.1.0"\n'
    if "extends" in stack:
        manifest += f'kind = "framework"\nbase = {json.dumps(stack["extends"], ensure_ascii=False)}\n'
    else:
        manifest += 'kind = "language"\n'
    shutil.copytree(root, out)
    (out / "pack.toml").write_text(manifest, encoding="utf-8", newline="\n")


def _fingerprint(layers: tuple[Path, ...]) -> list[str]:
    for kind in ("failing", "passing"):
        if not (layers[-1] / "fixtures" / kind).is_dir():
            raise ValueError(f"missing fixtures/{kind}")
    return [sys.platform, *(packs.tree_hash(layer) for layer in layers)]


def passed(directory: Path, name: str) -> bool:
    cache = state.runs_dir(directory) / "stack-tests.json"
    if not cache.is_file():
        return False
    entry = state.read_json(cache)["stacks"].get(name)
    if not entry:
        return False
    try:
        layers = project_layers(directory / "stacks" / name, pack_catalog(directory))
        return entry == _fingerprint(layers)
    except (OSError, ValueError):
        return False


def _problems(directory: Path, root: Path, commands: dict, checks: dict) -> list[str]:
    windows = commands.pop("windows", {})
    if sys.platform == "win32":
        commands = merge(commands, windows, commands=True)
    levels = commands.pop("check", {})
    commands.pop("junit", None)
    commands.update({f"check.{key}": cmd for key, cmd in levels.items()})
    if not commands and not checks:
        return ["no commands to test"]
    problems = []
    for kind in ("failing", "passing"):
        fixture = root / "fixtures" / kind
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(fixture, tmp, dirs_exist_ok=True)
            for key, cmd in commands.items():
                label = f"{root.name}-{kind}-{key}"
                result = run_project_command(Project(Path(tmp), directory), label, cmd, check_tree=False)
                if result.rejected or (result.exit_code == 0) != (kind == "passing"):
                    expected = "pass" if kind == "passing" else "fail"
                    problems.append(f"{kind} {key}: expected {expected}, got exit {result.exit_code} (log {result.log_path})")
    problems.extend(providers.fixture_problems(directory, root, checks, project=True))
    return problems


def doctor_rows(project: Project) -> list[dict]:
    paths = sorted((project.state / "stacks").glob("*/stack.toml"))
    if not paths:
        return []
    settings = config.load(project.state)
    installed = pack_catalog(project.state)
    rows, passed_stacks = [], {}
    for path in paths:
        root = path.parent
        if settings[f"stacks.{root.name}.mode"][0] == "off":
            continue
        try:
            layers = project_layers(root, installed)
            fingerprint = _fingerprint(layers)
            problems = _problems(project.state, root, load(*layers).get("commands", {}), load(root).get("providers", {}))
            if not problems:
                passed_stacks[root.name] = fingerprint
        except (OSError, ValueError) as exc:
            problems = [str(exc)]
        rows.append({"id": f"stack:{root.name}", "status": "fail" if problems else "ok",
                     "detail": ", ".join(problems) or "failing and passing fixtures verified",
                     "fix": "Fix the stack and rerun uf doctor" if problems else ""})
    runs = state.runs_dir(project.state)
    state.ensure_runs_dir(runs)
    state.write_json(runs / "stack-tests.json", {"schema_version": state.SCHEMA_VERSION, "stacks": passed_stacks})
    return rows
