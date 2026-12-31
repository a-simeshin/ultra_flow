"""Local step timings and wait estimates in seconds."""

import json
from collections import deque
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from time import monotonic

from ultra_flow import runtimes, state


@contextmanager
def timed(step: str, size: str, *, state_dir: Path = Path(".ultra_flow")):
    started = datetime.now(UTC).isoformat()
    start = monotonic()
    try:
        yield
    finally:
        record = {"step": step, "size": size, "started": started, "seconds": monotonic() - start}
        runs = state.runs_dir(state_dir)
        state.ensure_runs_dir(runs)
        with (runs / "steps.jsonl").open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record) + "\n")


def estimate(step: str, size: str, *, state_dir: Path = Path(".ultra_flow"), runtime: str = "claude-code") -> tuple[float | None, bool]:
    path = state.runs_dir(state_dir) / "steps.jsonl"
    recent = deque(maxlen=10)
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for line in f:
                record = json.loads(line)
                if record["step"] == step and record["size"] == size:
                    recent.append(record["seconds"])
    if recent:
        return median(recent), True
    return runtimes.load(runtime)["wait_defaults"].get(step), False
