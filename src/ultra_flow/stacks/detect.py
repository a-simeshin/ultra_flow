"""Find stack roots and resolve the commands for a repository-relative changed file."""

import json
import re
import sys
from dataclasses import dataclass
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


@dataclass(frozen=True)
class Entry:
    base: str | None
    rules: dict
    root: Path
    inherited: tuple[Path, ...] = ()
    overlay: bool = False


def pack_catalog(state: Path) -> dict[str, Entry]:
    catalog = {}
    for pack in packs.installed(state).values():
        root = pack.root
        if not (root / "stack.toml").is_file():
            continue
        meta = _read(root / "pack.toml") if (root / "pack.toml").is_file() else {}
        stack = _read(root / "stack.toml")
        base = meta.get("base") if meta.get("kind") == "framework" else None
        errors = (check_pack(meta) if meta else []) + check_stack(stack, root, base=base)
        if errors:
            raise ValueError(f"{pack.name}: {', '.join(errors)}")
        catalog[pack.name] = Entry(base, stack.get("detect", {}), root, overlay="extends" in stack)
    return catalog


def project_layers(root: Path, installed: dict) -> tuple[Path, ...]:
    data = _read(root / "stack.toml")
    if errors := check_stack(data, root, project=True):
        raise ValueError(f"{root.name}: {', '.join(errors)}")
    layers = [root]
    name = data.get("extends")
    while name is not None:
        if name not in installed or installed[name].root in layers:
            raise ValueError(f"{root.name}: missing or circular base pack {name!r}")
        layers.append(installed[name].root)
        name = installed[name].base
    return tuple(reversed(layers))


def catalog_for(state: Path) -> dict:
    installed = pack_catalog(state)
    catalog = installed.copy()
    # An exported stack retains its extends field and inherits detection rules too.
    overlays = {name: entry.root for name, entry in installed.items() if entry.overlay}
    overlays.update((path.parent.name, path.parent) for path in sorted((state / "stacks").glob("*/stack.toml")))
    for name, root in overlays.items():
        layers = project_layers(root, installed)
        catalog[name] = Entry(None, load(*layers).get("detect", {}), root, layers[:-1], overlay=True)
    return catalog


def _layers(names, catalog):
    known = [name for name in names if name in catalog]
    languages = [name for name in known if not catalog[name].overlay and catalog[name].base is None]
    frameworks = [name for name in known if catalog[name].base in languages]
    projects = [name for name in known if catalog[name].overlay]
    return languages + frameworks + projects or ["unknown"]


def _match(folder: Path, filenames: list[str], catalog: dict) -> list[str]:
    markers = {marker for entry in catalog.values() for marker in entry.rules.get("markers", [])}
    candidates = (MANIFESTS | markers).intersection(filenames)
    files = {f for f in candidates if not (folder / f).is_symlink() and (folder / f).is_file()}
    dependencies = manifest_dependencies(folder, files)
    matches = [name for name, entry in catalog.items()
               if files.intersection(entry.rules.get("markers", []))
               or any(dep.lower() in dependencies for dep in entry.rules.get("dependencies", []))]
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
    return directory, names, effective_stack(names, catalog), entry


def effective_stack(names, catalog):
    layers = [layer for name in names if name in catalog for layer in (*catalog[name].inherited, catalog[name].root)]
    return load(*dict.fromkeys(layers))



def native_commands(commands: dict) -> dict:
    if sys.platform == "win32":
        return merge(commands, commands.get("windows", {}), commands=True)
    return commands


def manifest_dependencies(folder: Path, files: set[str]) -> set[str]:
    dependencies = set()
    for name in files:
        try:
            dependencies.update(_dependencies(folder / name))
        except ValueError:
            continue  # An incomplete manifest can still be a marker.
    return dependencies
