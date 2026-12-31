"""Runtime updates that break hooks: the hook format check, the tested version range and hook liveness."""

import json
import re
import shutil
import subprocess
from pathlib import Path

from ultra_flow import project as project_
from ultra_flow import runtimes, state
from ultra_flow.hooks import gates
from ultra_flow.hooks.event import Event

FILE = "hook-health.json"
VERSION_TIMEOUT = 1.5  # seconds: the version probe must not slow the session start down
_OPS = {"==": lambda a, b: a == b, "!=": lambda a, b: a != b, "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b,
        "<": lambda a, b: a < b, ">": lambda a, b: a > b, "~=": lambda a, b: a >= b}


def format_problems(required: dict[str, type], payload: dict) -> list[str]:
    return [f"{k} ({t.__name__})" for k, t in required.items() if not isinstance(payload.get(k), t)]


def _parse(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", version)[:3])


def in_range(version: str, tested: str) -> bool:
    # ponytail: numeric release parts only, ~= is read as >=; pre-releases and wildcards would need packaging
    parts = [re.match(r"\s*(==|!=|<=|>=|~=|<|>)\s*(\S+)", p).groups() for p in tested.split(",")]
    return all(_OPS[op](_parse(version), _parse(bound)) for op, bound in parts)


def version(descriptor: dict) -> str | None:
    cmd = descriptor["version_command"]
    exe = shutil.which(cmd[0])  # PATHEXT on Windows finds a .cmd launcher
    if exe is None:
        return None
    try:
        out = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=VERSION_TIMEOUT, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    found = re.search(r"\d+(?:\.\d+)+", out)
    return found[0] if found else None


def count(event: Event) -> None:
    """Every hook call counts its event kind in the session file, so the next session can tell which events went missing."""
    if event.session_id:
        events = gates._session(event.session_id).get("events", {})
        gates._remember(event.session_id, events=events | {event.kind: events.get(event.kind, 0) + 1})


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False).stdout.strip()


def _previous(root: Path, session_id: str) -> dict | None:
    sessions = gates._session_file(session_id).parent
    found = []
    for f in sessions.glob("*.json") if sessions.is_dir() else []:
        if f.stem == Path(session_id).name:
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("project") == str(root) and "head" in data:
            found.append((f.stat().st_mtime, data))
    return max(found, key=lambda x: x[0])[1] if found else None


def read(state_dir: Path) -> dict:
    path = state.runs_dir(state_dir) / FILE
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def session_start(event: Event) -> None:
    """Check the runtime version and the previous session's events; record what is wrong in runs/hook-health.json."""
    project = project_.find(Path(event.cwd))
    if project is None or not event.session_id or event.source == "compact":
        return
    descriptor = runtimes.load(event.runtime)
    ver = version(descriptor)
    lines = []
    if ver and not in_range(ver, descriptor["tested"]):
        lines.append(f"uf: {event.runtime} {ver} is not tested with this uf version (tested {descriptor['tested']}).")
    head = _git(project.root, "rev-parse", "HEAD")
    prev = _previous(project.root, event.session_id)
    phrase = True
    if prev:
        seen, who = prev.get("events", {}), f"{prev.get('runtime', 'the runtime')} {prev.get('version') or ''}".strip()
        # ponytail: dirty files may predate the previous session; a per-session file list would need the PreToolUse we lost
        edited = head != prev["head"] or bool(_git(project.root, "status", "--porcelain", "--untracked-files=no"))
        if edited and not seen.get("pre_tool"):
            lines.append(f"uf: the previous session ({who}) changed files but uf saw no PreToolUse event: "
                         "those edits were not checked. Run `uf scope` on the open change and `uf doctor`.")
        if seen.get("stop") and not seen.get("prompt"):
            phrase = False
            lines.append(f"uf: the previous session ({who}) sent no UserPromptSubmit event: approval by phrase is off, "
                         "use the approve command.")
    gates._remember(event.session_id, project=str(project.root), head=head, runtime=event.runtime, version=ver)
    state.ensure_runs_dir(state.runs_dir(project.state))
    state.write_json(state.runs_dir(project.state) / FILE, {"lines": lines, "phrase_approval": phrase, "runtime": event.runtime, "version": ver})
