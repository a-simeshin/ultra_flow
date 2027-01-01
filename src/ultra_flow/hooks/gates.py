"""Hook gates behind the canonical event: write modules, the session bootstrap, approval by phrase, the stop check."""

import json
import re
from dataclasses import asdict
from functools import partial
from pathlib import Path

from ultra_flow import approval, config, journal, modules, state
from ultra_flow import project as project_
from ultra_flow.contract import model
from ultra_flow.hooks import session, snapshot
from ultra_flow.hooks.event import WRITES, Event, Verdict, say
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


def _snapshot(project: Project) -> list[dict]:
    """Open changes for the write gate; rebuild the fast path snapshot when its inputs moved."""
    state = project.state
    paths = [state / "changes", state / "config.toml", state / "principles.toml", config.user_file(), state / "uf.lock", state / "modules",
             state / "profiles", *state.glob("profiles/*/profile.toml")]
    for change in sorted((state / "changes").glob("*/")):
        paths += [change, change / "contract.json", change / "approval.json", change / "review.md", change / "journal.jsonl"]
    inputs = snapshot.stat([str(p) for p in paths])  # before reading, so an edit in between leaves the snapshot stale
    changes = open_changes(project)
    if snapshot.load(state) is None:
        mods = [m for m in modules.discover(state).values() if "pre_tool" in m.events]
        cfg = config.load(state)
        listed = [[m.id, config.mode(cfg, m.id)] for m in mods]
        fast = all(m.id in builtins.BUILTINS and m.path.is_relative_to(modules.builtin_dir()) for m in mods) and all(
            mode in ("block", "off") for _, mode in listed)
        from ultra_flow import profiles

        snapshot.save(state, inputs, changes, listed, fast, profiles.deny_commands(state))
    return changes


PLAN_EXIT = ("This is an ultra_flow project: approving this plan does not approve the work. The analyst turns the "
             "plan into an ultra_flow change, and the change is approved separately before any write.")


def plan_exit(event: Event) -> Verdict | None:
    """ExitPlanMode in a uf project: context that the plan becomes a change for approval; never a decision."""
    if event.tool != "plan_exit" or project_.find(Path(event.cwd)) is None:
        return None
    return Verdict("context", context=PLAN_EXIT)


def shell_gate(event: Event) -> Verdict | None:
    """A shell command matching a profile's deny_commands is denied: the agent prepares it, the human runs it."""
    command = event.input.get("command")
    if event.tool != "shell" or not isinstance(command, str):
        return None
    project = project_.find(Path(event.cwd))
    if project is None:
        return None
    _snapshot(project)
    from ultra_flow import deny

    reason = deny.match(command, (snapshot.load(project.state) or {}).get("deny", []))
    return Verdict("deny", reason) if reason else None


def route(event: Event) -> Verdict | None:
    """A foreign lifecycle skill (Skill tool or slash command) is denied with the uf step that replaces it."""
    if event.kind == "pre_tool" and event.tool == "skill":
        skill, args = event.input.get("skill"), event.input.get("args")
    elif event.kind == "prompt_expansion":
        skill, args = event.raw.get("command_name"), event.raw.get("command_args")
    else:
        return None
    project = project_.find(Path(event.cwd))
    if project is None or not isinstance(skill, str) or not skill:
        return None
    from ultra_flow import coexist

    reason = coexist.route(project.root, skill, args if isinstance(args, str) else "")
    return Verdict("deny", reason) if reason else None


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
    path = project.rel(target)
    if not path.startswith((builtins.PLAN, ".ultra_flow/")):
        if session.mismatch(project.state, event.runtime).exists():
            return Verdict("deny", f"uf: {event.runtime} changed the hook format. Run `uf update` or set ULTRA_FLOW=off.")
        if project_.is_v1_installed(project):
            return Verdict("deny", project_.V1_MESSAGE)
    changes = _snapshot(project)
    for m, mode, run, report in _modules("pre_tool", event, project, changes, [path]):
        if verdict := modules.evaluate(m, mode, run, report):
            from ultra_flow import coexist

            if coexist.exempt(project.root, path):
                return None  # declared bookkeeping of a detected framework, checked only when a module would deny
            state.record_catch(project.state, m.id, "denied_writes")
            return Verdict("deny", say(verdict, event.agent))
    return None


def post_tool(event: Event) -> Verdict | None:
    """After a subagent returns, post_tool modules report as context; they never block."""
    if event.tool in WRITES:
        from ultra_flow.formatting import format_written

        target = project_.target(event)
        if target is None or target.is_symlink() or not target.is_file() or event.raw.get("is_error"):
            return None
        project = project_.find(target.parent)
        if project is None:
            return None
        name = project.rel(target)
        if name.startswith((".ultra_flow/", ".git/")):
            return None
        _, message, ok = format_written(project, name)
        return None if ok else Verdict("context", context=message)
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


def _journal_sizes(project: Project) -> dict[str, int]:
    return {p.parent.name: len(journal.read(project.state, p.parent.name)) for p in (project.state / "changes").glob("*/journal.jsonl")}


def turn_start(event: Event) -> None:
    """Record each change's journal length when a human prompt starts a turn."""
    project = project_.find(Path(event.cwd))
    if project is None or not event.session_id or not (event.prompt or "").strip():
        return  # GigaCode sends an empty prompt after tool results; that is not a new turn
    active = session.read(event.session_id).get("project") or str(project.root)
    session.remember(event.session_id, project=active, journals=_journal_sizes(project))


def stop_gate(event: Event) -> Verdict | None:
    """When the state moved this turn, stop modules may ask the agent to continue once (next-check)."""
    project = project_.find(Path(event.cwd))
    memory = session.read(event.session_id) if event.session_id else {}
    if project is None or "journals" not in memory:
        return None
    before = memory["journals"]
    moved = [name for name, size in _journal_sizes(project).items() if size > before.get(name, 0)]
    extra = {"moved": moved, "next": render(project, moved[0] if len(moved) == 1 else None, session_id=event.session_id) if moved else ""}
    for m, mode, run, report in _modules("stop", event, project, open_changes(project), [], extra):
        if verdict := modules.evaluate(m, mode, run, report):
            return Verdict("block", verdict["reason"])
    return None


def activate(project: Project, session_id: str | None) -> str:
    """Load the first rules file and the same bootstrap used by the first prompt."""
    contexts = []
    for name in ("AGENTS.md", "CLAUDE.md"):
        path = project.root / name
        if path.is_file():
            with path.open("rb") as f:
                data = f.read(8193)
            contexts.append(data[:8192].decode("utf-8", errors="replace"))
            if len(data) > 8192:
                contexts.append(f"uf: {name} truncated at 8 KB.")
            break
    out = builtins.bootstrap({"project": str(project.root), "event": {"session_id": session_id}, "include_next": True})
    if session_id:
        memory = session.read(session_id)
        switched = memory.get("project") != str(project.root)
        session.remember(session_id, project=str(project.root), bootstrapped=True,
                         auto=False if switched else memory.get("auto", False), journals=_journal_sizes(project))
    contexts.append(out["context"])
    if out.get("reason"):
        contexts.append(out["reason"])
    return "\n\n".join(contexts)


def cwd_changed(event: Event) -> None:
    """Switch the session's active project; CwdChanged output never reaches the model, so the next prompt carries the rules."""
    project = project_.find(Path(event.raw["new_cwd"]))
    if project is None or event.agent == "sub" or not event.session_id:
        return
    active = session.read(event.session_id).get("project")
    if active == str(project.root) or (not active and project_.find(Path(event.raw["old_cwd"])) == project):
        return
    session.remember(event.session_id, switched=activate(project, event.session_id))


def switched(event: Event) -> Verdict | None:
    """Give the agent the rules of the project a CwdChanged switched to, once, on the next prompt."""
    text = session.read(event.session_id).get("switched") if event.session_id else None
    if not text:
        return None
    session.remember(event.session_id, switched=None)
    return Verdict("context", context=text)


def bootstrap(event: Event) -> Verdict | None:
    """Inject the session bootstrap on the first prompt of a session and again after compaction; never for subagents."""
    project = project_.find(Path(event.cwd))
    if project is None or event.agent == "sub" or not event.session_id:
        return None
    if event.kind == "session_start" and event.source != "compact":
        return None
    if event.kind == "prompt" and (session.read(event.session_id).get("bootstrapped") or not (event.prompt or "").strip()):
        return None
    contexts = []
    for _m, _mode, run, _report in _modules(event.kind, event, project, open_changes(project), []):
        out = run()
        contexts += [text for text in (out.get("context"), out["reason"] if out["verdict"] == "fail" else "") if text]
    session.remember(event.session_id, bootstrapped=True)
    return Verdict("context", context="\n\n".join(contexts)) if contexts else None


def approve_by_phrase(event: Event) -> Verdict | None:
    """Approval in chat or by /ultra_flow:approve (approval-phrase decides, uf records); other messages are remarks."""
    project = project_.find(Path(event.cwd))
    if project is None:
        return None
    from ultra_flow import config_set

    match = re.fullmatch(r"approve setup ([0-9a-f]{4})[.!]?", (event.prompt or "").strip(), re.IGNORECASE)
    if match and event.kind == "prompt" and event.agent != "sub":
        return Verdict("context", context=approval.approve_setup(project.state, match[1], event.prompt.strip()))
    raw = event.raw
    if (event.kind == "prompt_expansion" and str(raw.get("command_name", "")).endswith("approve")
            and str(raw.get("command_args", "")).strip() == "setup"):  # user-only command: the model cannot expand it
        return Verdict("context", context=approval.approve_setup(project.state, None, "/ultra_flow:approve setup"))

    pending = [{"name": c, "nonce": a["nonce"]} for c in journal.open_changes(project.state)
               if (a := approval.read(project.state, c)) and a.get("status") == "pending"]
    relaxation = config_set.pending(project.state)
    if not pending and not relaxation:
        return None
    text = f"/{raw.get('command_name', '')} {raw.get('command_args', '')}" if event.kind == "prompt_expansion" else event.prompt
    if not (text or "").strip():
        return None  # GigaCode sends a second, empty UserPromptSubmit
    from ultra_flow import coexist

    require = config.load(project.state).get("approval.require_nonce", (False, ""))[0] or bool(coexist.asking(project.root))
    extra = {"text": text, "pending": pending, "require_nonce": bool(require), "config_nonce": relaxation and relaxation["nonce"]}
    for _m, _mode, run, _report in _modules(event.kind, event, project, open_changes(project), [], extra):
        out = run()
        if out.get("approve_config"):
            try:
                keys = config_set.approve(project.state, out["approve_config"], text.strip())
            except (OSError, ValueError) as exc:
                return Verdict("context", context=f"uf: {exc}")
            return Verdict("context", context=f"APPROVED config: the human approved the relaxation; applied {', '.join(keys)}.")
        if out.get("approve"):
            try:
                approval.record(project.state, out["approve"], out["by"], text.strip(), event.session_id, event.prompt_id)
            except state.StateError as exc:
                return Verdict("context", context=f"uf: {exc}")
            return Verdict("context", context=f"APPROVED {out['approve']}: the human approved the change; building may start.")
        if out["verdict"] == "fail" and out["reason"]:
            return Verdict("context", context=out["reason"])
    return None


def auto_mode(event: Event) -> Verdict | None:
    """A human-typed /ultra_flow:auto [<change>|off] turns autonomous mode on or off (prompts only, never tool input)."""
    from ultra_flow import auto

    project = project_.find(Path(event.cwd))
    if project is None or event.agent == "sub":
        return None
    raw = event.raw
    text = f"/{raw.get('command_name', '')} {raw.get('command_args', '')}" if event.kind == "prompt_expansion" else event.prompt or ""
    line = auto.toggle(project, text, event.session_id)
    return Verdict("context", context=line) if line else None
