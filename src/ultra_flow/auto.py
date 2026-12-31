"""Autonomous mode: a human-typed /ultra_flow:auto lets a PASS review approve a change (uf approve --auto)."""

import json
import re
from datetime import UTC, datetime
from pathlib import Path

from ultra_flow import approval, journal, state
from ultra_flow.hooks import session
from ultra_flow.project import Project

COMMAND = re.compile(r"^/ultra_flow:auto(?:\s+(\S+))?\s*$", re.IGNORECASE)


def _file(state_dir: Path, change: str) -> Path:
    return state_dir / "changes" / change / "auto.json"


def toggle(project: Project, text: str, session_id: str | None) -> str | None:
    """Apply a typed /ultra_flow:auto [<change>|off]; the context line for the agent, or None for other text."""
    m = COMMAND.match(text.strip())
    if not m:
        return None
    arg = m[1]
    if arg and arg.lower() == "off":
        if session_id:
            session.remember(session_id, auto=False)
        for change in journal.open_changes(project.state):
            _file(project.state, change).unlink(missing_ok=True)
        return "uf: autonomous mode is off; every change needs the human's approval."
    if arg:
        if not (project.state / "changes" / arg / "contract.json").is_file():
            return f"uf: no change {arg}; autonomous mode did not change."
        state.write_json(_file(project.state, arg), {"schema_version": state.SCHEMA_VERSION, "by_message": text.strip(),
                                                     "at": datetime.now(UTC).isoformat(timespec="seconds"), "session_id": session_id})
        return f"uf: autonomous mode is on for {arg}: a PASS review approves it through `uf approve --auto {arg}`."
    if not session_id:
        return "uf: the runtime sent no session id; name the change: /ultra_flow:auto <change>."
    session.remember(session_id, auto=True, by_message=text.strip(), project=str(project.root))
    return "uf: autonomous mode is on for this session: a PASS review approves a change through `uf approve --auto <change>`."


def authorised_by(project: Project, change: str) -> str | None:
    """The human message that enabled autonomous mode for this change, or None."""
    path = _file(project.state, change)
    if path.is_file():
        return state.read_json(path)["by_message"]
    sessions = session.session_file("x").parent
    # ponytail: uf approve runs outside the hook and cannot tell its session, so any auto session of this project counts
    for f in sorted(sessions.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True) if sessions.is_dir() else []:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("auto") and data.get("project") == str(project.root):
            return data["by_message"]
    return None


def review_problem(project: Project, change: str) -> str | None:
    """None when review.md starts with `Verdict: PASS` and names the current approval hash, else what is wrong."""
    path = project.state / "changes" / change / "review.md"
    if not path.is_file():
        return f"{change}: no review; .ultra_flow/changes/{change}/review.md is missing"
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "Verdict: PASS":
        return f"{change}: the review verdict is not PASS"
    current = approval.approval_hash(project.state, change)[0]
    if f"Hash: {current}" not in (line.strip() for line in lines):
        return f"{change}: the review is for another plan or configuration (expected Hash: {current})"
    return None
