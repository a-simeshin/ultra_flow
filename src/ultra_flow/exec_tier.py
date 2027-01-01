"""uf exec-tier <change> --runtime <id>: the execution tier and parallel flag of an approved change on a runtime."""

import argparse
import json
import re
import sys
from pathlib import Path

from ultra_flow import plan_exec, project, runtimes, state


def _verified(fact: dict) -> bool:
    return fact.get("status") == "verified"


def tier(descriptor: dict, run: bool = False) -> dict:
    """Tier 1 needs a verified engine, parallel needs verified isolation; `uf run` (tier 3) brings its own worktrees."""
    facts = descriptor["facts"]
    if run:
        if facts["headless"]["status"] == "false":
            raise state.StateError(f"{descriptor['id']}: no headless mode, so uf run cannot drive it")
        return {"tier": 3, "parallel": True}
    value = str(facts["tier_m"].get("value", "2"))
    found = re.search(r"[123]", value)
    t = int(found.group()) if found else 2
    if t == 1 and not _verified(facts["engine"]):
        t = 2  # an unverified engine is not scripted; managed subagents are checked the same way
    t = min(t, 2)  # ponytail: tier 3 only on request (--run); the descriptor's "3 for parallel" is a suggestion
    parallel = _verified(facts["parallel_isolation"]) and "sequential" not in value
    return {"tier": t, "parallel": parallel}


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change")
    parser.add_argument("--runtime", required=True)
    parser.add_argument("--run", action="store_true", help="tier 3: uf run drives builders through headless mode")


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
        return 2
    try:
        descriptor = runtimes.load(args.runtime)
    except (OSError, ValueError) as exc:
        print(f"uf: unknown runtime {args.runtime}: {exc}", file=sys.stderr)
        return 2
    try:
        plan, _ = plan_exec.plan(p, args.change)
        result = {"change": args.change, "runtime": args.runtime, "class": plan["class"]}
        if plan["class"] == "M":
            result |= tier(descriptor, args.run)
        else:
            result |= {"tier": None, "parallel": False}  # S and below: the main agent builds, uf checks once
    except state.StateError as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=1))
    return 0
