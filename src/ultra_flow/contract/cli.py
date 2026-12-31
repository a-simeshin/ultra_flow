"""uf change name, uf contract [show|check] <change>."""

import argparse
import base64
import json
import os
import sys
from pathlib import Path

from ultra_flow import project, state
from ultra_flow.contract import model, openspec
from ultra_flow.next import render


def find_project(args: argparse.Namespace, quiet: bool = False) -> project.Project | None:
    p = project.find(Path(args.project))
    if p is None and not quiet:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
    return p


def unique_name(p: project.Project | None, slug: str) -> str:
    for _ in range(20):
        name = f"{slug}-{base64.b32encode(os.urandom(5)).decode().lower()[:4]}"
        if p is None or not (p.state / "changes" / name).exists():
            return name
    raise state.StateError("could not find a free change name")


def change_name(args: argparse.Namespace) -> int:
    try:
        print(unique_name(find_project(args, quiet=True), args.slug))
        return 0
    except state.StateError as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1


def contract(args: argparse.Namespace) -> int:
    p = find_project(args)
    if p is None:
        return 2
    try:
        if args.action is None:
            openspec.convert(p, args.change)
            print(render(p, args.change, files=[p.state / "changes" / args.change / "contract.json"]))
            return 0
        c = state.read_json(p.state / "changes" / args.change / "contract.json")
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if args.action == "show":
        print(json.dumps(c, indent=1) if args.json else "\n".join(f"{t['id']}  {t['title']}  {', '.join(t['files'])}" for t in c.get("tasks", [])))
        return 0
    problems = model.validate(c)
    for problem in problems:
        print(f"{args.change}: {problem}")
    return 1 if problems else 0


def add_name(p: argparse.ArgumentParser) -> None:
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("name").add_argument("slug")


def add_contract(p: argparse.ArgumentParser) -> None:
    p.add_argument("action", nargs="?", choices=["show", "check"])
    p.add_argument("change")
    p.add_argument("--json", action="store_true")


def plan(p: project.Project, name: str) -> dict:
    openspec.check_name(name)
    path = p.state / "changes" / name / "contract.json"
    if path.exists():
        contract = state.read_json(path)
        if problems := model.validate(contract):
            raise state.StateError("\n".join(problems))
        return contract
    change = p.root / "openspec/changes" / name
    if not change.is_dir():
        raise state.StateError(f"unknown change: {name}")
    tasks = change / "tasks.md"
    return {"source": "openspec", "tasks": openspec.tasks(tasks) if tasks.exists() else []}
