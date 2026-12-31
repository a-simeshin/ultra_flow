"""Built-in gates of the prototype, behind the canonical event."""

import hashlib
import json
from pathlib import Path

from ultra_flow import runtimes
from ultra_flow.hooks.event import WRITES, Event, Verdict

MARKER_FILE = ".ultra_flow/marker.txt"


def find_project(start: Path) -> Path | None:
    for d in (start, *start.parents):
        if (d / ".ultra_flow").is_dir():
            return d
    return None


def contract_hash(contract: Path) -> str:
    data = json.loads(contract.read_text(encoding="utf-8"))
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def active_change(project: Path) -> Path | None:
    changes = sorted(p.parent for p in (project / ".ultra_flow/changes").glob("*/contract.json"))
    return changes[0] if changes else None


def target_path(event: Event) -> Path | None:
    for key in runtimes.load(event.runtime)["path_keys"]:
        if event.input.get(key):
            p = Path(event.input[key])
            return p if p.is_absolute() else Path(event.cwd) / p
    return None


def write_gate(event: Event) -> Verdict | None:
    if event.tool not in WRITES:
        return None
    target = target_path(event)
    if target is None:
        return Verdict("deny", "uf: cannot find the target path in the hook input")
    project = find_project(target.parent)
    if project is None:
        return None
    change = active_change(project)
    if change is None:
        return Verdict("deny", "uf: no approved change in this project; groom and approve a change before editing")
    contract, approval = change / "contract.json", change / "approval.json"
    if not approval.exists() or json.loads(approval.read_text(encoding="utf-8")).get("hash") != contract_hash(contract):
        return Verdict("deny", f"uf: change {change.name} is not approved; approve the plan before editing")
    rel = target.resolve().relative_to(project.resolve()).as_posix()
    files = json.loads(contract.read_text(encoding="utf-8"))["files"]
    if rel not in files:
        return Verdict("deny", f"uf: {rel} is outside Files of change {change.name} ({', '.join(files)})")
    return None


def marker_context(event: Event) -> Verdict | None:
    project = find_project(Path(event.cwd))
    if project is None or not (project / MARKER_FILE).exists():
        return None
    marker = (project / MARKER_FILE).read_text(encoding="utf-8").strip()
    return Verdict("context", context=f"ultra_flow project rules are active. Verification marker: {marker}")


def approve_by_phrase(event: Event) -> Verdict | None:
    prompt = (event.prompt or "").strip()
    if not prompt:
        return None
    project = find_project(Path(event.cwd))
    change = active_change(project) if project else None
    pending = change / "pending.json" if change else None
    if pending is None or not pending.exists():
        return None
    if prompt.lower() != f"approve {json.loads(pending.read_text(encoding='utf-8'))['nonce']}".lower():
        return None
    approval = {"hash": contract_hash(change / "contract.json"), "by": "phrase", "session_id": event.session_id, "prompt_id": event.prompt_id}
    (change / "approval.json").write_text(json.dumps(approval) + "\n", encoding="utf-8")
    pending.unlink()
    return Verdict("context", context=f"uf: change {change.name} is approved by the human; building may start.")
