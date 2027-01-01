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
    """None when the latest review cycle is PASS for the current plan, else what is wrong."""
    from ultra_flow.gates import review

    if not review.file(project, change).is_file():
        return f"{change}: no review; .ultra_flow/changes/{change}/review.md is missing"
    verdict = review.status(project, change)["verdict"]
    if verdict == "stale":
        return f"{change}: the review is for another plan; review the current plan again"
    return None if verdict == "PASS" else f"{change}: the review verdict is {verdict}, not PASS"


def approve_after_review(project: Project, change: str) -> str | None:
    """After uf review record: approve automatically when autonomous mode is on and the review is PASS."""
    message = authorised_by(project, change)
    if not message or review_problem(project, change):
        return None
    approval.request(project.state, change)  # a new request binds the review that just passed
    approval.record(project.state, change, "auto", message)
    return f"APPROVED {change} (auto): the PASS review approved it; autonomous mode was enabled by {message!r}"
