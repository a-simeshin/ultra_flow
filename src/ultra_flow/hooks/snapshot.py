"""The hook's precomputed decision state, .ultra_flow/runs/hook-state.json, valid while its inputs keep mtime and size."""

import json
import os
from pathlib import Path

SCHEMA_VERSION = 1
FILE = "hook-state.json"


def path(state: Path) -> Path:
    return state / "runs" / FILE


def stat(paths: list[str]) -> list[list]:
    out = []
    for p in paths:
        try:
            st = os.stat(p)
            out.append([p, st.st_mtime_ns, st.st_size])
        except OSError:
            out.append([p, None, None])
    return out


def load(state: Path) -> dict | None:
    """The snapshot when every input still has the recorded mtime and size, else None."""
    # ponytail: mtime and size, as specified; an edit of equal size within one mtime tick is missed until the next change
    try:
        data = json.loads(path(state).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if data.get("schema_version") != SCHEMA_VERSION or stat([p for p, _, _ in data["inputs"]]) != data["inputs"]:
        return None
    return data


def save(state: Path, inputs: list[list], changes: list[dict], modules: list[list], fast: bool, deny: list[str] | None = None) -> None:
    """Write the snapshot; `inputs` were stated before `changes` were read, so a concurrent edit makes it stale."""
    target = path(state)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not (target.parent / ".gitignore").exists():
        (target.parent / ".gitignore").write_text("*\n", encoding="utf-8", newline="\n")
    tmp = target.with_name(f".{FILE}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps({"schema_version": SCHEMA_VERSION, "inputs": inputs, "changes": changes,
                               "modules": modules, "fast": fast, "deny": deny or []}), encoding="utf-8")
    os.replace(tmp, target)
