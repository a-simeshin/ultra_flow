"""Find stack roots and resolve the commands for a repository-relative changed file."""

import json
import re
import sys
from pathlib import Path

from ultra_flow import config, packs, project
from ultra_flow.stacks import STACK, _read, check_pack, check_stack, load, merge

# Common project boundaries still matter when no matching pack is installed.
MANIFESTS = {"package.json", "tsconfig.json", "pyproject.toml", "requirements.txt", "setup.py",
             "Cargo.toml", "go.mod", "pom.xml", "build.gradle", "build.gradle.kts", "composer.json",
             "Gemfile", "CMakeLists.txt", "mix.exs", "pubspec.yaml", "Package.swift"}
SKIP = {".git", project.STATE, ".venv", "venv", "node_modules", "vendor", "target", "dist", "__pycache__"}


def _dependencies(path: Path) -> set[str]:
    if path.name == "requirements.txt":
        values = path.read_text(encoding="utf-8").splitlines()
    elif path.suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        keys = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies", "require", "require-dev")
        return {name for key in keys if isinstance(data, dict) and isinstance(data.get(key), dict) for name in data[key]}
    elif path.suffix == ".toml":
        data = _read(path)
        values = []
        tool = data.get("tool")
        poetry = tool.get("poetry") if isinstance(tool, dict) else None
        for table in (data, data.get("project"), poetry):
            if isinstance(table, dict):
                for key in ("dependencies", "dev-dependencies", "build-dependencies"):
                    if isinstance(table.get(key), (dict, list)):
                        values.extend(table[key])
    else:
        return set()
    return {match[1].lower() for value in values if isinstance(value, str)
            and (match := re.match(r"\s*([\w.-]+)", value))}


def catalog_for(state: Path) -> dict:
    catalog = {}
    for pack in packs.installed(state).values():
        root = pack.root
        if not (root / "stack.toml").is_file():
            continue
        meta = _read(root / "pack.toml") if (root / "pack.toml").is_file() else {}
        stack = _read(root / "stack.toml")
        errors = (check_pack(meta) if meta else []) + check_stack(stack, root)
        if errors:
            raise ValueError(f"{pack.name}: {', '.join(errors)}")
        base = meta.get("base") if meta.get("kind") == "framework" else None
        catalog[pack.name] = (base, stack.get("detect", {}), root)
    return catalog


def _layers(names, catalog):
    languages = [name for name in names if name in catalog and catalog[name][0] is None]
    frameworks = [name for name in names if name in catalog and catalog[name][0] in languages]
    return languages + frameworks or ["unknown"]


def _match(folder: Path, filenames: list[str], catalog: dict) -> list[str]:
    markers = {marker for _, rules, _ in catalog.values() for marker in rules.get("markers", [])}
    candidates = (MANIFESTS | markers).intersection(filenames)
    files = {f for f in candidates if not (folder / f).is_symlink() and (folder / f).is_file()}
    dependencies = set()
    for name in files:
        try:
            dependencies.update(_dependencies(folder / name))
        except ValueError:
            continue  # An incomplete manifest can still be a marker.
    matches = [name for name, (_, rules, _) in catalog.items()
               if files.intersection(rules.get("markers", []))
               or any(dep.lower() in dependencies for dep in rules.get("dependencies", []))]
    return _layers(sorted(matches), catalog) if matches or files & MANIFESTS else []


def detect(p: project.Project, catalog: dict) -> dict:
    result = {}
    for folder, dirs, files in p.root.walk():
        dirs[:] = sorted(set(dirs) - SKIP)
        names = _match(folder, files, catalog)
        if names:
            result[p.rel(folder)] = names
    return result or {".": ["unknown"]}


def for_file(p: project.Project, catalog: dict, file: str) -> dict:
    directory, names, stack, entry = resolve(p, catalog, file)
    overrides = {key: entry[key] for key in STACK["commands"] if key in entry}
    commands = merge(stack.get("commands", {}), overrides, commands=True)
    return {"path": directory.as_posix(), "stacks": names, "commands": commands}


def mapping(state: Path, relative: Path) -> tuple[Path | None, dict]:
    entries = config.path_entries(state)
    directory = next((d for d in relative.parents if d in entries), None)
    return directory, entries.get(directory, {})


def resolve(p: project.Project, catalog: dict, file: str) -> tuple[Path, list[str], dict, dict]:
    """Keep pack suggestions separate from executable project commands until uf trust exists."""
    relative = Path(file)
    if relative.anchor or ".." in relative.parts:
        raise ValueError("expected a repository-relative file")
    directory, entry = mapping(p.state, relative)
    if directory is not None:
        names = _layers(entry.get("stacks", []), catalog)
    else:
        for directory in relative.parents:
            folder = p.root / directory
            if folder.is_dir() and folder.resolve() == folder:
                names = _match(folder, [f.name for f in folder.iterdir()], catalog)
                if names:
                    break
        else:
            directory, names = Path("."), ["unknown"]
    stack = load(*(catalog[name][2] for name in names if name in catalog))
    return directory, names, stack, entry


def native_commands(commands: dict) -> dict:
    if sys.platform == "win32":
        return merge(commands, commands.get("windows", {}), commands=True)
    return commands
