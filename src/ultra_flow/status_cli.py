"""uf status [<change>] [--json], uf task <change> <task> start|pass|fail [--message]."""

import argparse
import json
import sys
from pathlib import Path

from ultra_flow import journal, project, state


def _state(args: argparse.Namespace) -> Path | None:
    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
    return p.state if p else None


def add_status(p: argparse.ArgumentParser) -> None:
    p.add_argument("change", nargs="?")
    p.add_argument("--json", action="store_true")


def _line(s: dict) -> str:
    progress = f" {s['task']} of {s['tasks']}" if s["state"] == "building" else ""
    last = s["last_event"]
    return f"{s['change']}\t{s['state']}{progress}\t" + (f"last: {last['event']} at {last['at']}" if last else "no events")


def status(args: argparse.Namespace) -> int:
    s = _state(args)
    if s is None:
        return 2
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
    s = _state(args)
    if s is None:
        return 2
    try:
        ids = [t["id"] for t in state.read_json(s / "changes" / args.change / "contract.json")["tasks"]]
    except (OSError, ValueError, KeyError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if args.task not in ids:
        print(f"uf: {args.change} has no task {args.task!r} (tasks: {', '.join(ids)})", file=sys.stderr)
        return 1
    if args.result == "start":
        journal.append(s, args.change, "task_start", task=args.task)
    else:
        journal.append(s, args.change, "task_result", task=args.task, result=args.result, message=args.message)
    return 0
