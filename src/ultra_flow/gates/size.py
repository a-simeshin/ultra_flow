"""Classify planned files using the nearest build manifest."""

import argparse
import json
import re
import subprocess
import sys
import tomllib
from dataclasses import asdict
from fnmatch import fnmatchcase
from pathlib import Path

from ultra_flow import profiles
from ultra_flow.contract import cli, model
from ultra_flow.principles import config
from ultra_flow.scan import b1

MANIFESTS = ("pom.xml", "build.gradle", "build.gradle.kts", "package.json", "pyproject.toml", "Cargo.toml", "go.mod")
MIGRATION = re.compile(r"(^|/)(db/migration|migrations?|changelog)/|\.changelog\.(xml|ya?ml|sql)$", re.IGNORECASE)
CONTRACT = re.compile(
    r"openapi|swagger|\.proto$|\.avsc$|\.graphql$|(^|/)application(-[\w-]+)?\.(properties|ya?ml)$", re.IGNORECASE
)


def module(root: Path, path: str) -> str:
    for directory in (root / path).parents:
        if directory == root or root not in directory.parents:
            break
        if any((directory / manifest).is_file() for manifest in MANIFESTS):
            return directory.relative_to(root).as_posix()
    return "."


RANK = ("XS", "S", "M", "L")
CLASSES = ".ultra_flow/classes.toml"


def floors(root: Path) -> list[dict]:
    """The [[floor]] entries of .ultra_flow/classes.toml: class plus any of paths, min_files, trigger."""
    path = root / CLASSES
    if not path.is_file():
        return []
    entries = tomllib.loads(path.read_text(encoding="utf-8")).get("floor", [])
    for e in entries:
        if not isinstance(e, dict) or e.get("class") not in RANK or not {"paths", "min_files", "trigger"} & set(e):
            raise ValueError(f"{CLASSES}: each [[floor]] needs class (XS, S, M, L) and paths, min_files or trigger")
    return entries


def _triggers(root: Path, files: list[str]) -> list[str]:
    """Profile triggers (globs in profile.toml) that match a planned file, as '<file> (profile <name>)'."""
    state = root / ".ultra_flow"
    hits = []
    for f in files:
        for name in profiles.for_file(state, f) if state.is_dir() else []:
            try:
                globs = profiles.resolve(state, name)[0].get("triggers", [])
            except profiles.ProfileError:
                continue  # a missing or broken profile is reported by uf config and uf doctor, not by the class floor
            if any(fnmatchcase(f, g) for g in globs):
                hits.append(f"{f} (profile {name})")
    return hits


def classify(root: Path, files: list[str]) -> tuple[str, list[str]]:
    """The floor: built-in signals (B7), profile triggers, then the highest matching classes.toml floor."""
    if not files:
        return "Research", ["no files"]
    modules = {module(root, f) for f in files}
    contract = [f for f in files if CONTRACT.search(f)]
    migration = [f for f in files if MIGRATION.search(f)]
    triggers = _triggers(root, files)
    why = [f"{len(files)} files", f"modules: {', '.join(sorted(modules))}"]
    if contract:
        why.append(f"contract: {', '.join(contract)}")
    if migration:
        why.append(f"migration: {', '.join(migration)}")
    if triggers:
        why.append(f"trigger: {', '.join(triggers)}")
    if migration or triggers or (contract and len(modules) > 1):
        cls = "L"
    elif contract or len(files) > 3 or len(modules) > 1:
        cls = "M"
    else:
        cls = "XS" if len(files) <= 2 else "S"
    signals = {"contract": contract, "migration": migration, "profile": triggers}
    for e in floors(root):
        hit = ([f for f in files if any(fnmatchcase(f, g) for g in e.get("paths", []))] if "paths" in e else None,
               len(files) >= e["min_files"] if "min_files" in e else None,
               bool(signals.get(e["trigger"])) if "trigger" in e else None)
        if any(hit) and RANK.index(e["class"]) > RANK.index(cls):
            cls = e["class"]
            why.append(f"{CLASSES} floor {cls}: " + ", ".join(
                x for x, h in zip((f"paths {', '.join(hit[0] or [])}", f"min_files {e.get('min_files')}",
                                   f"trigger {e.get('trigger')}"), hit) if h))
    return cls, why


def below_floor(root: Path, contract: dict) -> str | None:
    """A lint problem when the declared class is below the floor; raising it is allowed."""
    declared = contract.get("class")
    floor, why = classify(root, model.files(contract))
    if declared in RANK and floor in RANK and RANK.index(declared) < RANK.index(floor):
        return f"class {declared} is below the floor {floor}: {'; '.join(why)}"
    return None


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change")
    parser.add_argument("--base", help="compare the working tree with this ref (default: contract base or HEAD)")
    parser.add_argument("--json", action="store_true")


def default_base(root: Path) -> str:
    head = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "HEAD"], cwd=root, capture_output=True, check=False)
    if head.returncode == 0:
        return "HEAD"
    return subprocess.check_output(["git", "hash-object", "-t", "tree", "--stdin"], cwd=root, input=b"").decode().strip()


def limit(principles: dict) -> int:
    return principles.get("b1", {}).get("limit", 200)


def measure(root: Path, plan: dict, principles: dict, base: str | None = None) -> dict:
    report = b1.count(root, base or plan.get("base_sha") or default_base(root), None, principles)
    return dict(asdict(report), total=report.total, limit=limit(principles))


def lines(report: dict) -> list[str]:
    return [
        f"B1: {report['total']} production lines (limit {report['limit']})",
        *(f"  {path}: {count}" for path, count in report["counted"].items()),
        *(f"  excluded: {path} ({reason})" for path, reason in report["excluded"].items()),
        *(f"  binary: {path}" for path in report["binary"]),
    ]


def run(args: argparse.Namespace) -> int:
    p = cli.find_project(args)
    if p is None:
        return 2
    try:
        plan = cli.plan(p, args.change)
        cls, reasons = classify(p.root, model.files(plan))
        report = None
        if (p.root / ".git").exists() or args.base:
            report = measure(p.root, plan, config.read(p.state), args.base)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"class": cls, "reasons": reasons, "b1": report}))
        return 0
    print(f"{cls}: {'; '.join(reasons)}")
    if report:
        print("\n".join(lines(report)))
    return 0
