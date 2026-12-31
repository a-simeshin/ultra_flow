"""Hook gates behind the canonical event: write modules, the session bootstrap, approval by phrase, the stop check."""

import json
import os
from dataclasses import asdict
from functools import partial
from pathlib import Path

from ultra_flow import approval, config, journal, modules, state
from ultra_flow import project as project_
from ultra_flow.contract import model
from ultra_flow.hooks.event import WRITES, Event, Verdict
from ultra_flow.modules import builtins, protocol
from ultra_flow.next import render
from ultra_flow.project import Project


def active_change(project: Project) -> Path | None:
    changes = sorted(p.parent for p in (project.state / "changes").glob("*/contract.json"))
    return changes[0] if changes else None


def open_changes(project: Project) -> list[dict]:
    out = []
    for path in sorted((project.state / "changes").glob("*/contract.json")):
        if journal.status(project.state, path.parent.name)["state"] in ("parked", "cancelled"):
            continue  # a parked or cancelled change gates nothing
        reason = approval.check(project.state, path.parent.name)
        out.append({"name": path.parent.name, "approved": reason is None, "reason": reason or "",
                    "files": model.files(json.loads(path.read_text(encoding="utf-8")))})
    return out


def _say(verdict: dict, agent: str) -> str:
    if agent == "sub":
        return f"{verdict['reason']}; stop and report this to the orchestrator"
    return f"{verdict['reason']}; {verdict['next']}" if verdict.get("next") else verdict["reason"]


def _builtin(check, req: dict) -> dict:
    return {"reason": "", **check(req)}


def _modules(kind: str, event: Event, project: Project, changes: list[dict], paths: list[str], extra: dict | None = None):
    """Yield (module, mode, run, report) for every module on this event kind that is not off."""
    cfg = config.load(project.state)
    report = modules.report_path(project.state, changes[0]["name"] if changes else "project")
    ev = {k: v for k, v in asdict(event).items() if k != "raw"}
    response = event.raw.get("tool_response")
    display = response.get("returnDisplay") if isinstance(response, dict) else None
    status = response.get("status") if isinstance(response, dict) else None
    if isinstance(display, dict) and display.get("status") == "background":  # GigaCode's fork subagent returns at launch
        status = "async_launched"
    ev["response_status"] = status
    for m in modules.discover(project.state).values():
        mode = config.mode(cfg, m.id)
        if kind not in m.events or mode == "off":
            continue
        req = {**protocol.request(m, ev, project.root, None, None, mode, paths), "changes": changes, **(extra or {})}
        own = builtins.BUILTINS.get(m.id) if m.path.is_relative_to(modules.builtin_dir()) else None
        run = partial(_builtin, own, req) if own else partial(protocol.run, m, req, project.root, report)
        yield m, mode, run, report


def write_gate(event: Event) -> Verdict | None:
    """Run every pre_tool module on a file-tool write; the first blocking verdict denies."""
    if event.tool not in WRITES:
        return None
    target = project_.target(event)
    if target is None:
        return Verdict("deny", "uf: cannot find the target path in the hook input")
    project = project_.find(target.parent)
    if project is None:
        return None
    for m, mode, run, report in _modules("pre_tool", event, project, open_changes(project), [project.rel(target)]):
        if verdict := modules.evaluate(m, mode, run, report):
            return Verdict("deny", _say(verdict, event.agent))
    return None


def post_tool(event: Event) -> Verdict | None:
    """After a subagent returns, post_tool modules report as context; they never block."""
    if event.tool != "agent":
        return None
    project = project_.find(Path(event.cwd))
    if project is None:
        return None
    contexts = []
    for _m, _mode, run, _report in _modules("post_tool", event, project, open_changes(project), []):
        if text := run().get("context"):
            contexts.append(text)
    return Verdict("context", context="\n\n".join(contexts)) if contexts else None


def _session_file(session_id: str) -> Path:
    """Per-session hook memory outside the repository: turn start and whether the bootstrap was injected."""
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return cache / "ultra_flow/sessions" / f"{Path(session_id).name}.json"


def _session(session_id: str) -> dict:
    path = _session_file(session_id)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _remember(session_id: str, **data) -> None:
    path = _session_file(session_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_session(session_id) | data), encoding="utf-8")


def _journal_sizes(project: Project) -> dict[str, int]:
    return {p.parent.name: len(journal.read(project.state, p.parent.name)) for p in (project.state / "changes").glob("*/journal.jsonl")}


def turn_start(event: Event) -> None:
    """Record each change's journal length when a human prompt starts a turn."""
    project = project_.find(Path(event.cwd))
    if project is None or not event.session_id or not (event.prompt or "").strip():
        return  # GigaCode sends an empty prompt after tool results; that is not a new turn
    _remember(event.session_id, project=str(project.root), journals=_journal_sizes(project))


def stop_gate(event: Event) -> Verdict | None:
    """When the state moved this turn, stop modules may ask the agent to continue once (next-check)."""
    project = project_.find(Path(event.cwd))
    session = _session(event.session_id) if event.session_id else {}
    if project is None or "journals" not in session:
        return None
    before = session["journals"]
    moved = [name for name, size in _journal_sizes(project).items() if size > before.get(name, 0)]
    extra = {"moved": moved, "next": render(project, moved[0] if len(moved) == 1 else None) if moved else ""}
    for m, mode, run, report in _modules("stop", event, project, open_changes(project), [], extra):
        if verdict := modules.evaluate(m, mode, run, report):
            return Verdict("block", verdict["reason"])
    return None


def bootstrap(event: Event) -> Verdict | None:
    """Inject the session bootstrap on the first prompt of a session and again after compaction; never for subagents."""
    project = project_.find(Path(event.cwd))
    if project is None or event.agent == "sub" or not event.session_id:
        return None
    if event.kind == "session_start" and event.source != "compact":
        return None
    if event.kind == "prompt" and (_session(event.session_id).get("bootstrapped") or not (event.prompt or "").strip()):
        return None
    contexts = []
    for _m, _mode, run, _report in _modules(event.kind, event, project, open_changes(project), []):
        out = run()
        contexts += [text for text in (out.get("context"), out["reason"] if out["verdict"] == "fail" else "") if text]
    _remember(event.session_id, bootstrapped=True)
    return Verdict("context", context="\n\n".join(contexts)) if contexts else None


def approve_by_phrase(event: Event) -> Verdict | None:
    """Approval in chat or by /ultra_flow:approve (approval-phrase decides, uf records); other messages are remarks."""
    project = project_.find(Path(event.cwd))
    if project is None:
        return None
    pending = [{"name": c, "nonce": a["nonce"]} for c in journal.open_changes(project.state)
               if (a := approval.read(project.state, c)) and a.get("status") == "pending"]
    if not pending:
        return None
    raw = event.raw
    text = f"/{raw.get('command_name', '')} {raw.get('command_args', '')}" if event.kind == "prompt_expansion" else event.prompt
    require = config.load(project.state).get("approval.require_nonce", (False, ""))[0]
    extra = {"text": text, "pending": pending, "require_nonce": bool(require)}
    for _m, _mode, run, _report in _modules(event.kind, event, project, open_changes(project), [], extra):
        out = run()
        if out.get("approve"):
            try:
                approval.record(project.state, out["approve"], out["by"], text.strip(), event.session_id, event.prompt_id)
            except state.StateError as exc:
                return Verdict("context", context=f"uf: {exc}")
            return Verdict("context", context=f"APPROVED {out['approve']}: the human approved the change; building may start.")
        if out["verdict"] == "fail" and out["reason"]:
            return Verdict("context", context=out["reason"])
    return None
