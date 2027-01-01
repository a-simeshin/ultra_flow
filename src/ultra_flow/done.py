"""uf done <change>: with B9 on, the change is done only when CI on its branch is green."""

import argparse
import re
import sys
import time
from pathlib import Path

from ultra_flow import coexist, config, forge, journal, project, readiness, state, wait
from ultra_flow.next import render
from ultra_flow.principles import config as principles
from ultra_flow.principles.registry import PRINCIPLES

POLL = 30  # seconds between CI polls


def b9_mode(state_dir: Path) -> str:
    entry = principles.read(state_dir).get("principles", {}).get("B9", {})
    default = next(p.default_mode for p in PRINCIPLES if p.id == "B9")
    return "off" if not entry.get("enabled", default != "off") else entry.get("mode", default)


def push_guard(p: project.Project) -> str | None:
    """The guard that stops the agent from pushing, or None; `[done] push = "human" | "agent"` overrides detection."""
    setting = config.load(p.state).get("done.push", (None,))[0]
    if setting in ("human", "agent"):
        return "done.push = human" if setting == "human" else None
    descriptors, _ = coexist.load(p.root)
    guards = [g for f in coexist.detect(p.root, descriptors) for g in descriptors[f["id"]].get("git_guards", [])]
    return next((g for g in guards if re.search(r"\bpush\b", g)), None)


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("change")
    p.add_argument("--branch", help="the branch whose CI decides (default: the current branch)")
    p.add_argument("--no-wait", action="store_true", help="print the CI state once and exit")


def _report(checks: forge.Checks) -> str:
    lines = [f"CI: {checks.state}" + (f" ({checks.url})" if checks.url else "")]
    lines += [f"  {d['name']}: {d['state']}" + (f" {d['url']}" if d.get("url") else "") for d in checks.details if d["state"] != "success"]
    return "\n".join(lines)


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    if p is None:
        print("uf: not inside a uf project", file=sys.stderr)
        return 2
    contract = p.state / "changes" / args.change / "contract.json"
    if not contract.is_file():
        print(f"uf: no change {args.change}", file=sys.stderr)
        return 1
    if state.read_json(contract).get("kind") == "readiness" and (bad := readiness.failing(p, fresh=True)):
        print(f"uf: {args.change} stays open: Level A still fails: {', '.join(bad)}; fix it and run uf done again", file=sys.stderr)
        return 1
    if b9_mode(p.state) == "off":
        journal.append(p.state, args.change, "done", ci="not required")
        print(f"{args.change}: done (B9 off: CI not required)")
        return 0
    branch = args.branch or forge._git(p, "rev-parse", "--abbrev-ref", "HEAD")
    timeout = float(config.load(p.state).get("b9.timeout", (60, ""))[0]) * 60
    size = state.read_json(contract).get("class", "XS")
    if guard := push_guard(p):
        print(f"Next: push {branch} yourself ({guard} blocks the agent), then I wait for CI")
    checks = forge.pr_checks(p, branch)
    if args.no_wait:
        print(_report(checks))
        return 0 if checks.state == "success" else 1
    with wait.timed("ci", size, state_dir=p.state):
        end = time.monotonic() + timeout
        while checks.state in ("pending", "none") and time.monotonic() < end:
            time.sleep(POLL)
            checks = forge.pr_checks(p, branch)
    print(_report(checks))
    if checks.state == "success":
        journal.append(p.state, args.change, "done", ci="success", url=checks.url)
        print(f"{args.change}: done")
        return 0
    if checks.state == "failure":
        print(f"{args.change} stays in verifying: fix the failing checks, push, and run uf done again", file=sys.stderr)
        return 1
    print(render(p, args.change))
    print(f"uf: CI did not finish within {timeout / 60:g} minutes" + (f"; watch {checks.url}" if checks.url else ""), file=sys.stderr)
    return 1
