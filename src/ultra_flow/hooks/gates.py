"""Built-in gates of the prototype, behind the canonical event."""

import json
from pathlib import Path

from ultra_flow import approval
from ultra_flow import project as project_
from ultra_flow.contract import model
from ultra_flow.hooks.event import WRITES, Event, Verdict
from ultra_flow.project import Project

MARKER_FILE = "marker.txt"


def active_change(project: Project) -> Path | None:
    changes = sorted(p.parent for p in (project.state / "changes").glob("*/contract.json"))
    return changes[0] if changes else None


def write_gate(event: Event) -> Verdict | None:
    if event.tool not in WRITES:
        return None
    target = project_.target(event)
    if target is None:
        return Verdict("deny", "uf: cannot find the target path in the hook input")
    project = project_.find(target.parent)
    if project is None:
        return None
    change = active_change(project)
    if change is None:
        return Verdict("deny", "uf: no approved change in this project; groom and approve a change before editing")
    contract = change / "contract.json"
    reason = approval.check(project.state, change.name)
    if reason:
        return Verdict("deny", f"uf: {reason}; approve the plan before editing")
    rel = project.rel(target)
    files = model.files(json.loads(contract.read_text(encoding="utf-8")))
    if not any(project_.same_path(rel, f) for f in files):
        return Verdict("deny", f"uf: {rel} is outside Files of change {change.name} ({', '.join(files)})")
    return None


def marker_context(event: Event) -> Verdict | None:
    project = project_.find(Path(event.cwd))
    if project is None or not (project.state / MARKER_FILE).exists():
        return None
    marker = (project.state / MARKER_FILE).read_text(encoding="utf-8").strip()
    return Verdict("context", context=f"ultra_flow project rules are active. Verification marker: {marker}")


def approve_by_phrase(event: Event) -> Verdict | None:
    prompt = (event.prompt or "").strip()
    if not prompt:
        return None
    project = project_.find(Path(event.cwd))
    change = active_change(project) if project else None
    pending = approval.read(project.state, change.name) if change else None
    if not pending or pending.get("status") != "pending":
        return None
    if prompt.lower() != f"approve {pending['nonce']}".lower():
        return None
    approval.record(project.state, change.name, "phrase", prompt, event.session_id, event.prompt_id)
    return Verdict("context", context=f"uf: change {change.name} is approved by the human; building may start.")
