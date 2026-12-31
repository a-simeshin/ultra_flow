"""Classify planned files using the nearest build manifest."""

import argparse
import re
import sys
from pathlib import Path

from ultra_flow.contract import cli, model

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


def run(args: argparse.Namespace) -> int:
    p = cli.find_project(args)
    if p is None:
        return 2
    try:
        cls, reasons = classify(p.root, model.files(cli.plan(p, args.change)))
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    print(f"{cls}: {'; '.join(reasons)}")
    return 0
