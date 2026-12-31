"""uf approve --request|--record <change>, uf check <change>."""

import argparse
import sys
from pathlib import Path

from ultra_flow import approval, project, state
from ultra_flow.contract import cli as contract_cli
from ultra_flow.gates import lint


def _project(args: argparse.Namespace) -> project.Project | None:
    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
    return p


def add_approve(p: argparse.ArgumentParser) -> None:
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--request", metavar="CHANGE")
    g.add_argument("--record", metavar="CHANGE")
    p.add_argument("--by", choices=sorted(approval.BY))
    p.add_argument("--message", default="")
    p.add_argument("--session")
    p.add_argument("--prompt")


def approve(args: argparse.Namespace) -> int:
    p = _project(args)
    if p is None:
        return 2
    s = p.state
    try:
        if args.request:
            if problems := lint.lint(p, args.request, contract_cli.plan(p, args.request)):
                for problem in problems:
                    print(f"uf: {args.request}: {problem}", file=sys.stderr)
                print("uf: fix the lint problems before requesting approval", file=sys.stderr)
                return 1
            nonce = approval.request(s, args.request)["nonce"]
            print(f"Approval requested for {args.request}. To approve, type: approve {nonce}  (or /ultra_flow:approve {args.request})")
            return 0
        if not args.by:
            print("uf: --record needs --by", file=sys.stderr)
            return 2
        approval.record(s, args.record, args.by, args.message, args.session, args.prompt)
        print(f"APPROVED {args.record}")
        return 0
    except (state.StateError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1


def add_check(p: argparse.ArgumentParser) -> None:
    p.add_argument("change")


def check(args: argparse.Namespace) -> int:
    p = _project(args)
    if p is None:
        return 2
    try:
        reason = approval.check(p.state, args.change)
    except (state.StateError, ValueError) as exc:
        reason = str(exc)
    if reason:
        print(f"uf: {reason}", file=sys.stderr)
        return 1
    print(f"{args.change}: approved and current")
    return 0
