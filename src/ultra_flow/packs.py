"""Fetch data-only packs and pin their cached trees in uf.lock."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path

from ultra_flow import project, state

REPOSITORY = "https://github.com/a-simeshin/ultra_flow"
SCHEMA_VERSION = 1


def cache() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "ultra_flow/packs"


@dataclass(frozen=True)
class Pack:
    name: str
    source: str
    version: str
    sha256: str
    third_party: bool

    @property
    def root(self) -> Path:
        for part in (self.name, self.version):
            if not isinstance(part, str) or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.+!-]*", part):
                raise ValueError(f"invalid pack name or version: {part!r}")
        return cache() / self.name / self.version

    def verify(self) -> None:
        actual = tree_hash(self.root)
        if actual != self.sha256:
            raise ValueError(f"{self.name}: sha256 mismatch: expected {self.sha256}, found {actual}")


def tree_hash(root: Path) -> str:
    if not root.is_dir():
        raise ValueError(f"missing pack: {root}")
    paths = []
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f"unsupported pack entry: {path}")
        if path.is_file():
            paths.append(path)
    return state.content_hash(paths, root=root)


def read_lock(directory: Path) -> dict[str, Pack]:
    path = directory / "uf.lock"
    if not path.exists():
        return {}
    try:
        entries = tomllib.loads(path.read_text(encoding="utf-8")).get("packs", [])
        return {p.name: p for p in (Pack(**entry) for entry in entries)}
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def read_packages(directory: Path) -> list[dict]:
    """The [[package]] entries of uf.lock: uf and its dependencies as wheels (see ultra_flow.lock)."""
    path = directory / "uf.lock"
    return tomllib.loads(path.read_text(encoding="utf-8")).get("package", []) if path.exists() else []


def write_lock(directory: Path, packs: dict[str, Pack], packages: list[dict] | None = None) -> None:
    """Write uf.lock; packages=None keeps the [[package]] entries already in the file."""
    packages = read_packages(directory) if packages is None else packages
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".uf.lock.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"schema_version = {SCHEMA_VERSION}\n")
            for table, rows in (("package", packages), ("packs", [asdict(p) for p in packs.values()])):
                for row in rows:
                    f.write(f"\n[[{table}]]\n")
                    for key, value in row.items():
                        f.write(f"{key} = {json.dumps(value, ensure_ascii=False)}\n")
        os.replace(tmp, directory / "uf.lock")
    finally:
        Path(tmp).unlink(missing_ok=True)


def installed(directory: Path) -> dict[Path, Pack]:
    roots = {}
    for pack in read_lock(directory).values():
        pack.verify()
        roots[pack.root / "modules"] = pack
    return roots


def fetch(source: str, root: Path) -> Pack:
    requirement = re.fullmatch(r"([a-zA-Z0-9][a-zA-Z0-9_.-]*)==([a-zA-Z0-9_.+!-]+)", source)
    official = False
    if source.startswith("git+https://"):
        url, _, ref = source[4:].rpartition("@")
        if not url.startswith("https://") or not ref:
            raise ValueError("expected git+https://...@<ref>")
        git = ["git", "clone", "--depth", "1"]
        if re.fullmatch("[0-9a-fA-F]{40}", ref):
            subprocess.run([*git, "--no-checkout", url, root], check=True)
            subprocess.run(["git", "-C", root, "fetch", "--depth", "1", "origin", ref], check=True)
            subprocess.run(["git", "-C", root, "checkout", "--detach", "FETCH_HEAD"], check=True)
        else:
            subprocess.run([*git, "--branch", ref, url, root], check=True)
        shutil.rmtree(root / ".git")
        url = url.rstrip("/").removesuffix(".git")
        name, version = url.rsplit("/", 1)[-1], ref.replace("/", "-")
        official = url.lower() == REPOSITORY
    elif requirement:
        name, version = requirement.groups()
        pip = shutil.which("pip") or "pip3"
        subprocess.run([pip, "download", "--no-deps", "--only-binary=:all:", "--dest", root.parent, source], check=True)
        wheels = list(root.parent.glob("*.whl"))
        if len(wheels) != 1:
            raise ValueError(f"expected one wheel for {source}")
        with zipfile.ZipFile(wheels[0]) as wheel:
            wheel.extractall(root)
        official = True
    else:
        local = Path(source).expanduser().resolve()
        if not local.is_dir() or root.resolve().is_relative_to(local):
            raise ValueError(f"expected a pack directory, git+https://...@<ref> or name==version: {source}")
        shutil.copytree(local, root, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        name, version = local.name, None

    digest = tree_hash(root)
    manifest = root / "pack.toml"
    if manifest.is_file() and not requirement:
        data = tomllib.loads(manifest.read_text(encoding="utf-8"))
        name = data.get("name", name)
        version = data.get("version", version)
    if not isinstance(name, str) or not name:
        raise ValueError("pack name must be a non-empty string")
    return Pack(name, source, version or digest, digest, not (official and name.startswith("uf-")))


def install(source: str) -> Pack:
    cache().mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache()) as tmp:
        root = Path(tmp) / "tree"
        pack = fetch(source, root)
        if any((root / "modules").glob("*/module.toml")):
            print("Executable pack code stays off until uf trust exists.")
        if pack.root.exists():
            pack.verify()
        else:
            pack.root.parent.mkdir(parents=True, exist_ok=True)
            root.rename(pack.root)
        return pack


def add(p: argparse.ArgumentParser) -> None:
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("add").add_argument("source")
    export = sub.add_parser("export", help="copy a project stack into a new pack directory")
    export.add_argument("name")
    export.add_argument("out", type=Path)
    sub.add_parser("list")
    sub.add_parser("remove").add_argument("name")


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    if not p:
        print("uf: no .ultra_flow project found", file=sys.stderr)
        return 1
    try:
        if args.action == "export":
            from ultra_flow.stacks.local import export

            export(p.state, args.name, args.out)
            return 0
        if args.action == "list":
            for pack in installed(p.state).values():
                print(f"{pack.name}\t{pack.version}\t{pack.source}\t{pack.sha256}")
            return 0
        packs = read_lock(p.state)
        if args.action == "add":
            pack = install(args.source)
            packs[pack.name] = pack
        elif packs.pop(args.name, None) is None:
            raise ValueError(f"pack not installed: {args.name}")
        write_lock(p.state, packs)
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
