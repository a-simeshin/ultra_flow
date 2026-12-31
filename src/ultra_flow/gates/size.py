"""Classify planned files using the nearest build manifest."""

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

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


def classify(root: Path, files: list[str]) -> tuple[str, list[str]]:
    if not files:
        return "Research", ["no files"]
    modules = {module(root, f) for f in files}
    contract = [f for f in files if CONTRACT.search(f)]
    migration = [f for f in files if MIGRATION.search(f)]
    why = [f"{len(files)} files", f"modules: {', '.join(sorted(modules))}"]
    if contract:
        why.append(f"contract: {', '.join(contract)}")
    if migration:
        why.append(f"migration: {', '.join(migration)}")
    if migration or (contract and len(modules) > 1):
        return "L", why
    if contract or len(files) > 3 or len(modules) > 1:
        return "M", why
    return ("XS" if len(files) <= 2 else "S"), why


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change")
    parser.add_argument("--base", help="compare the working tree with this ref (default: contract base or HEAD)")
    parser.add_argument("--json", action="store_true")


def _default_base(root: Path) -> str:
    head = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "HEAD"], cwd=root, capture_output=True, check=False)
    if head.returncode == 0:
        return "HEAD"
    return subprocess.check_output(["git", "hash-object", "-t", "tree", "--stdin"], cwd=root, input=b"").decode().strip()


def limit(principles: dict) -> int:
    return principles.get("b1", {}).get("limit", 200)


def measure(root: Path, plan: dict, principles: dict, base: str | None = None) -> dict:
    report = b1.count(root, base or plan.get("base_sha") or _default_base(root), None, principles)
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
