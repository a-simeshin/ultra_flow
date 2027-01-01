"""Per-session hook memory outside the repository: turn start, bootstrap, runtime version and event counts."""

import json
import os
from pathlib import Path

from ultra_flow.hooks.event import Event


def session_file(session_id: str) -> Path:
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return cache / "ultra_flow/sessions" / f"{Path(session_id).name}.json"


def read(session_id: str) -> dict:
    path = session_file(session_id)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def remember(session_id: str, **data) -> None:
    path = session_file(session_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(read(session_id) | data), encoding="utf-8")


def count(event: Event) -> None:
    """Every hook call counts its event kind, so the next session can tell which events went missing."""
    if event.session_id:
        events = read(event.session_id).get("events", {})
        remember(event.session_id, events=events | {event.kind: events.get(event.kind, 0) + 1})


def mismatch(directory: Path, runtime: str) -> Path:
    """A different uf installation version gets a fresh chance to parse the dialect."""
    from ultra_flow import __version__

    return directory / "runs" / f"format-{runtime}-{__version__}.broken"
