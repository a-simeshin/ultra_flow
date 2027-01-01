"""uf approve --request|--record <change>, uf check <change>."""

import argparse
import subprocess
import sys
from pathlib import Path

from ultra_flow import approval, auto, project, readiness, state
from ultra_flow.contract import cli as contract_cli
from ultra_flow.contract import model, openspec
from ultra_flow.gates import lint
from ultra_flow.next import render


def _project(args: argparse.Namespace) -> project.Project | None:
    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
    return p


def add_approve(p: argparse.ArgumentParser) -> None:
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--request", metavar="CHANGE")
    g.add_argument("--record", metavar="CHANGE")
    g.add_argument("--auto", metavar="CHANGE", help="approve from a PASS review when the human enabled autonomous mode")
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
        change = args.request or args.record or args.auto
        if refused := readiness.refusal(p, change):
            print(f"uf: {change}: {refused}", file=sys.stderr)
            return 1
        if args.request:
            plan = contract_cli.plan(p, args.request)
            if plan["source"] == "openspec" and (approval.read(s, args.request) or {}).get("status") == "stale":
                openspec.convert(p, args.request)
                plan = contract_cli.plan(p, args.request)
            if problems := lint.lint(p, args.request, plan):
                for problem in problems:
                    print(f"uf: {args.request}: {problem}", file=sys.stderr)
                print("uf: fix the lint problems before requesting approval", file=sys.stderr)
                return 1
            approval.request(s, args.request)
            print(f"Approval requested for {args.request}.")
            print(render(p, args.request, session_id=args.session))
            return 0
        if args.auto:
            message = auto.authorised_by(p, args.auto)
            problem = None if message else f"{args.auto}: autonomous mode is off; the human enables it with /ultra_flow:auto"
            if problem := problem or auto.review_problem(p, args.auto):
                print(f"uf: {problem}", file=sys.stderr)
                return 1
            approval.record(s, args.auto, "auto", message)
            print(f"APPROVED {args.auto} (auto)")
            print(render(p, args.auto, session_id=args.session))
            return 0
        if not args.by:
            print("uf: --record needs --by", file=sys.stderr)
            return 2
        approval.record(s, args.record, args.by, args.message, args.session, args.prompt)
        print(f"APPROVED {args.record}")
        print(render(p, args.record, session_id=args.session))
        return 0
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1


def add_check(p: argparse.ArgumentParser) -> None:
    p.add_argument("change")
    p.add_argument("--base", nargs="?", const="", metavar="REF",
                   help="compare planned files with REF (default: the default branch)")


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, check=False, errors="replace")
    if result.returncode:
        raise state.StateError(result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout


def _default_base(root: Path) -> str:
    head = subprocess.run(["git", "symbolic-ref", "-q", "refs/remotes/origin/HEAD"],
                          cwd=root, capture_output=True, check=False, text=True)
    branches = [head.stdout.strip().removeprefix("refs/remotes/origin/")] if not head.returncode else ["main", "master"]
    refs = set(_git(root, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes/origin").splitlines())
    for branch in branches:
        if f"refs/remotes/origin/{branch}" in refs:
            return f"origin/{branch}"
        if f"refs/heads/{branch}" in refs:
            return branch
    raise state.StateError("cannot determine the default branch; specify --base REF")


def _check_base(p: project.Project, change: str, ref: str) -> int:
    plan = contract_cli.plan(p, change)
    if not plan.get("base_sha"):
        raise state.StateError(f"{change} has no base to compare")
    ref = ref or _default_base(p.root)
    sha = _git(p.root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").strip()
    revisions = (plan["base_sha"], sha, "--")
    changed = _git(p.root, "diff", "--name-only", "-z", "--end-of-options", *revisions).split("\0")
    overlap = sorted(set(changed).intersection(model.files(plan)))
    if not overlap:
        print(f"rebase onto {ref} is enough")
        return 0
    approval.mark_stale(p.state, change, sha, overlap)
    print(f"{change}: plan is stale. Planned files changed on {ref}:")
    print(_git(p.root, "--literal-pathspecs", "diff", "--end-of-options", *revisions, *overlap))
    print(f"Next: request re-approval\n  uf contract {change}\n  uf approve --request {change}")
    return 1


def check(args: argparse.Namespace) -> int:
    p = _project(args)
    if p is None:
        return 2
    try:
        if args.base is not None:
            return _check_base(p, args.change, args.base)
        reason = approval.check(p.state, args.change)
    except (OSError, ValueError) as exc:
        reason = str(exc)
    if reason:
        print(f"uf: {reason}", file=sys.stderr)
        return 1
    print(f"{args.change}: approved and current")
    return 0
