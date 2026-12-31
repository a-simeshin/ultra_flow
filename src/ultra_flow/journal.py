"""Per-change journal: .ultra_flow/changes/<name>/journal.jsonl, append-only, committed; the change state derives from it."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from ultra_flow import config, state

STATES = ("grooming", "approved", "building", "verifying", "done", "parked", "cancelled")
SETS = {"contract": "grooming", "stale": "grooming", "approved": "approved", "task_start": "building", "task_result": "building",
        "verify": "verifying", "done": "done", "parked": "parked", "cancelled": "cancelled"}


def path(state_dir: Path, change: str) -> Path:
    return state_dir / "changes" / change / "journal.jsonl"


def append(state_dir: Path, change: str, event: str, **data) -> dict:
    entry = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "event": event, **data}
    line = (json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n").encode()
    p = path(state_dir, change)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o644)
    try:
        if os.name == "nt":  # Windows emulates O_APPEND as seek then write, which races across processes
            import msvcrt

            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)  # byte 0 as the lock; retries for about 10 s
            try:
                os.lseek(fd, 0, os.SEEK_END)
                os.write(fd, line)
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            os.write(fd, line)  # one write per line: O_APPEND keeps concurrent lines whole
    finally:
        os.close(fd)
    return entry


def read(state_dir: Path, change: str) -> list[dict]:
    p = path(state_dir, change)
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()] if p.exists() else []


def status(state_dir: Path, change: str) -> dict:
    events = read(state_dir, change)
    tasks = [t["id"] for t in state.read_json(state_dir / "changes" / change / "contract.json").get("tasks", [])]
    current, before_park, task = "grooming", "grooming", None
    failures, result = 0, None
    for e in events:
        if e["event"] == "resumed":
            current = before_park
        elif e["event"] in SETS:
            if e["event"] == "parked":
                before_park = current
            current = SETS[e["event"]]
        if e["event"] in ("contract", "stale", "approved"):
            task, failures, result = None, 0, None
        if e["event"] in ("task_start", "task_result") and e.get("task") in tasks:
            number = tasks.index(e["task"]) + 1
            if number != task:
                task, failures, result = number, 0, None
            if e["event"] == "task_result":
                result = e["result"]
                failures = failures + 1 if result == "fail" else 0
    out = {"change": change, "stuck": False, "state": current, "last_event": events[-1] if events else None}
    if current == "building":
        out |= {"task": task, "tasks": len(tasks), "last_result": result}
        if failures:
            limit = config.load(state_dir).get("stuck.max_failures", (3, None))[0]
            out["stuck"] = failures >= limit
    return out


def open_changes(state_dir: Path) -> list[str]:
    return [p.parent.name for p in sorted((state_dir / "changes").glob("*/contract.json")) if status(state_dir, p.parent.name)["state"] not in ("done", "cancelled")]
