"""uf change name, uf contract show|check."""

import argparse
import base64
import json
import os
import sys
from pathlib import Path

from ultra_flow import project, state
from ultra_flow.contract import model


def _state(args: argparse.Namespace, quiet: bool = False) -> Path | None:
    p = project.find(Path(args.project))
    if p is None and not quiet:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
    return p.state if p else None


def change_name(args: argparse.Namespace) -> int:
    root = _state(args, quiet=True)
    for _ in range(20):
        name = f"{args.slug}-{base64.b32encode(os.urandom(5)).decode().lower()[:4]}"
        if root is None or not (root / "changes" / name).exists():
            print(name)
            return 0
    print("uf: could not find a free change name", file=sys.stderr)
    return 1


def contract(args: argparse.Namespace) -> int:
    root = _state(args)
    if root is None:
        return 2
    try:
        c = state.read_json(root / "changes" / args.change / "contract.json")
    except state.StateError as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if args.action == "show":
        print(json.dumps(c, indent=1) if args.json else "\n".join(f"{t['id']}  {t['title']}  {', '.join(t['files'])}" for t in c.get("tasks", [])))
        return 0
    problems = model.validate(c)
    for p in problems:
        print(f"{args.change}: {p}")
    return 1 if problems else 0


def add_name(p: argparse.ArgumentParser) -> None:
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("name").add_argument("slug")


def add_contract(p: argparse.ArgumentParser) -> None:
    p.add_argument("action", choices=["show", "check"])
    p.add_argument("change")
    p.add_argument("--json", action="store_true")
