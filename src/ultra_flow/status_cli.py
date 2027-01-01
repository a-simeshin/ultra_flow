"""uf next [<change>] [--json], uf status [<change>] [--json], uf task <change> <task> start|pass|fail [--message]."""

import argparse
import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from ultra_flow import journal, project, readiness, state
from ultra_flow.gates import a4
from ultra_flow.next import describe, render


def _project(args: argparse.Namespace) -> project.Project | None:
    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
    return p


def add_change(p: argparse.ArgumentParser) -> None:
    p.add_argument("change", nargs="?")


def add_next(p: argparse.ArgumentParser) -> None:
    add_status(p)
    p.add_argument("--session")


def next_step(args: argparse.Namespace) -> int:
    p = _project(args)
    if p is None:
        return 2
    try:
        result = describe(p, args.change, session_id=args.session)
        print(json.dumps(result, ensure_ascii=False) if args.json else result["next"])
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    return 0


def add_status(p: argparse.ArgumentParser) -> None:
    add_change(p)
    p.add_argument("--json", action="store_true")


def _line(s: dict) -> str:
    progress = f" {s['task']} of {s['tasks']}" if s["state"] == "building" else ""
    if s["stuck"]:
        progress += " (stuck)"
    last = s["last_event"]
    return f"{s['change']}\t{s['state']}{progress}\t" + (f"last: {last['event']} at {last['at']}" if last else "no events")


def status(args: argparse.Namespace) -> int:
    p = _project(args)
    if p is None:
        return 2
    s = p.state
    try:
        rows = [journal.status(s, c) for c in ([args.change] if args.change else journal.open_changes(s))]
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(rows, indent=1, ensure_ascii=False) if args.json else "\n".join(map(_line, rows)) or "no open changes")
    return 0


def add_task(p: argparse.ArgumentParser) -> None:
    p.add_argument("change")
    p.add_argument("task")
    p.add_argument("result", choices=["start", "pass", "fail"])
    p.add_argument("--message", default="")


def task(args: argparse.Namespace) -> int:
    p = _project(args)
    if p is None:
        return 2
    s = p.state
    try:
        contract = state.read_json(s / "changes" / args.change / "contract.json")
        tasks = {t["id"]: t for t in contract["tasks"]}
        if args.task not in tasks:
            raise state.StateError(f"{args.change} has no task {args.task!r} (tasks: {', '.join(tasks)})")
        if args.result == "start":
            if refused := a4.evaluate(p, args.change, {}, "start"):
                print(f"uf: {refused['reason']}", file=sys.stderr)
                return 1
            if refused := readiness.refusal(p, args.change):
                print(f"uf: {args.change}: {refused}", file=sys.stderr)
                return 1
            journal.append(s, args.change, "task_start", task=args.task)
        else:
            from ultra_flow.validators import check_fast

            checks, failures = check_fast(p, args.change, contract, tasks[args.task])
            journal.append(s, args.change, "task_result", task=args.task, result="fail" if failures else args.result,
                           message=args.message, **{"check.fast": asdict(checks)})
            if failures:
                print("\n".join(failures), file=sys.stderr)
                return 1
        print(render(p, args.change))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    return 0
