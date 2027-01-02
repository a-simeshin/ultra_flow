"""Built-in modules: the same request and verdict dicts as external ones, called in process or via uf module run.

A pre_tool request carries `changes`: the open changes with `name`, `approved` (approved and current), `reason`
(why not) and `files`. A verdict may carry `next`, the step for the main agent; uf drops it for subagents.
"""

import json
import re
import sys
from fnmatch import fnmatchcase

from ultra_flow.contract import model
from ultra_flow.project import fold

PLAN = "openspec/changes/"
PROTECTED = (".ultra_flow/changes/*/approval.json", ".ultra_flow/changes/*/auto.json", ".ultra_flow/changes/*/journal.jsonl",
             ".ultra_flow/config.toml", ".ultra_flow/principles.toml")
PRINCIPLES = ".ultra_flow/principles.toml"
QUARANTINE = ".ultra_flow/quarantine.toml"


def _changes(req: dict) -> list[dict]:
    if "changes" in req:
        return req["changes"]
    c = req.get("contract")  # a single-change request, as an external caller may send
    return [{"name": req.get("change"), "approved": True, "reason": "", "files": model.files(c) if c else []}]


def _approved_files(req: dict) -> list[str]:
    return [f for c in _changes(req) if c["approved"] for f in c["files"]]


def scope(req: dict) -> dict:
    allowed = {fold(f) for f in _approved_files(req)}
    outside = [p for p in req.get("paths", []) if fold(p) not in allowed and not p.startswith(PLAN)]
    if not outside or not any(c["approved"] for c in _changes(req)):
        return {"verdict": "pass"}  # no approved change: the approval module answers
    named = "; ".join(f"{c['name']}: {', '.join(c['files'])}" for c in _changes(req) if c["approved"])
    return {"verdict": "fail", "reason": f"uf: {', '.join(outside)} outside Files of the approved changes ({named})",
            "next": "add the path to a task's Files and request approval again, or write inside Files",
            "findings": [{"path": p, "line": 0, "message": "outside Files"} for p in outside]}


def approval(req: dict) -> dict:
    changes = _changes(req)
    if any(c["approved"] for c in changes) or all(p.startswith(PLAN) for p in req.get("paths", [])):
        return {"verdict": "pass"}
    if not changes:
        return {"verdict": "fail", "reason": "uf: no approved change in this project",
                "next": "groom a change and request approval with uf approve --request <change>"}
    return {"verdict": "fail", "reason": "uf: " + "; ".join(c["reason"] for c in changes),
            "next": f"approve the plan: uf approve --request {changes[0]['name']}"}


def protected_state(req: dict) -> dict:
    allowed = {fold(f) for f in _approved_files(req)}
    hit = [p for p in req.get("paths", []) if any(fnmatchcase(fold(p), fold(g)) for g in PROTECTED)
           or (fold(p).startswith(".ultra_flow/") and fold(p) not in allowed)]
    if not hit:
        return {"verdict": "pass"}
    if any(fold(p) == PRINCIPLES for p in hit):
        return {"verdict": "fail", "reason": "uf: principles.toml is changed only through uf init --apply after approval",
                "next": "propose the principle change to the human; uf init --apply writes it after approval"}
    if any(fold(p) == QUARANTINE for p in hit):
        return {"verdict": "fail", "reason": "uf: quarantine.toml is changed only through an approved change that lists it in Files",
                "next": "propose the quarantine entries to the human in a change whose Files include .ultra_flow/quarantine.toml"}
    return {"verdict": "fail", "reason": f"uf: {', '.join(hit)} is uf state; it changes only through uf commands",
            "next": "use the uf command for this state (uf approve, uf config) instead of editing the file"}


def artifact(req: dict) -> dict:
    """After a subagent returns, report its artifact for every approved open change."""
    from pathlib import Path

    from ultra_flow import project
    from ultra_flow.gates import scope as scope_gate

    names = [c["name"] for c in _changes(req) if c["approved"]]
    event = req.get("event") or {}
    if not names:
        return {"verdict": "pass"}
    if (event.get("input") or {}).get("run_in_background") or event.get("response_status") == "async_launched":
        text = "\n".join(f"uf: {n}: the builder runs in the background, nothing is checked yet; when it finishes run `uf scope {n}`."
                         for n in names)
        return {"verdict": "pass", "context": text}
    p = project.find(Path(req["project"]))
    reports = [scope_gate.report(p, n) for n in names]
    context = "\n\n".join(text for text, _ in reports)
    if all(ok for _, ok in reports):
        return {"verdict": "pass", "context": context}
    return {"verdict": "fail", "reason": "uf: the builder's artifact needs attention (ESCALATE)", "context": context}


def next_check(req: dict) -> dict:
    """At stop: when the state moved this turn and the answer lacks the Next block, ask for it once."""
    event = req.get("event") or {}
    if event.get("continued") or not req.get("moved") or "**Next**" in (event.get("message") or ""):
        return {"verdict": "pass"}
    return {"verdict": "fail", "reason": "uf: the state moved this turn; end your answer with this block:\n\n" + req.get("next", "")}


BOOTSTRAP_LIMIT = 2400  # characters: about 600 tokens at 4 characters per token
APPROVAL = ("Approval: nothing outside openspec/changes/ is written before the human approves the change, "
            "by typing `approve <code>` from its Next block or running the approve command; uf records it.")


def crosswalk(root) -> list[str]:
    """Detected frameworks and where their process skills land in uf: facts for routing, not commands."""
    from ultra_flow import coexist

    descriptors, _ = coexist.load(root)
    found = [descriptors[f["id"]] for f in coexist.detect(root, descriptors)]
    if not found:
        return []
    steps: dict[str, list[str]] = {}
    for d in found:
        for rule in d.get("lifecycle", []):
            steps.setdefault(rule["route_to"].split()[-1], []).append(rule["skill"])
    lines = [f"Other frameworks here: {', '.join(d['id'] for d in found)}."]
    if steps:
        lines.append("Their process skills map to uf steps: " + "; ".join(f"{step}: {', '.join(skills)}" for step, skills in steps.items()) + ".")
    techniques = [f"{skill} ({step})" for d in found for skill, step in d.get("crosswalk", {}).items()]
    if techniques:
        lines.append("Their techniques run inside a uf step: " + ", ".join(techniques) + ".")
    return lines


def bootstrap(req: dict) -> dict:
    """The session bootstrap: project, open changes and states, how approval works, the session.bootstrap slot."""
    from pathlib import Path

    from ultra_flow import health, journal, project, slot_cli
    from ultra_flow.next import render

    p = project.find(Path(req["project"]))
    if p is None:
        return {"verdict": "pass"}
    states = [journal.status(p.state, c) for c in journal.open_changes(p.state)]
    session_id = (req.get("event") or {}).get("session_id")
    lines = [f"ultra_flow is active in {p.root} (session {session_id or 'unknown'}).",
             "Open changes: " + (", ".join(f"{s['change']} ({s['state']})" for s in states) or "none") + ".",
             APPROVAL, "Run `uf next` for the next step at any time."]
    lines += crosswalk(p.root)
    lines += health.read(p.state).get("lines", [])
    building = [s["change"] for s in states if s["state"] == "building"]
    if req.get("include_next"):
        # Activation renders the new project before committing the switch to session memory.
        lines += [render(p, change) for change in building or [None]]
    else:
        lines += [render(p, change, session_id=session_id) for change in building]
    lines += [t for t in [slot_cli.text("session.bootstrap", p)] if t]
    text = "\n".join(lines)
    if len(text) > BOOTSTRAP_LIMIT:
        return {"verdict": "fail", "context": text[:BOOTSTRAP_LIMIT],
                "reason": f"uf: the session bootstrap has {len(text)} characters, over {BOOTSTRAP_LIMIT}; shorten the session.bootstrap slot"}
    return {"verdict": "pass", "context": text}


PHRASES = ("yes", "i agree", "ok", "okay", "approved", "looks good", "lgtm", "go", "approve")
VOCABULARY = {w for p in PHRASES for w in p.split()}
COMMAND = re.compile(r"^/ultra_flow:approve\s+(\S+)\s*$", re.IGNORECASE)
CONFIG = re.compile(r"^approve config ([0-9a-f]{4})[.!]?$", re.IGNORECASE)
FEEDBACK = "uf: not an approval: treat the message as remarks, revise the plan and request approval again"


def approval_phrase(req: dict) -> dict:
    """An approval in chat: a short phrase from PHRASES, naming the change or its nonce when it must; else remarks.

    The request carries `text` (the prompt, or `/<command> <args>` of an expansion), `pending` (name and nonce of
    each change awaiting approval), `require_nonce` and `config_nonce` (a relaxation of settings awaiting approval).
    A pass with `approve` names the change to record; one with `approve_config` approves the settings.
    """
    text, pending = (req.get("text") or "").strip(), req.get("pending") or []
    config = CONFIG.match(text)
    if config and req.get("config_nonce"):
        if config[1].lower() == req["config_nonce"]:
            return {"verdict": "pass", "approve_config": req["config_nonce"], "by": "phrase"}
        return {"verdict": "fail", "reason": f"uf: no pending configuration change with nonce {config[1]}"}
    if not text or not pending:
        return {"verdict": "pass"}
    command = COMMAND.match(text)
    if command:
        if command[1] in {p["name"] for p in pending}:
            return {"verdict": "pass", "approve": command[1], "by": "command"}
        return {"verdict": "fail", "reason": f"uf: {command[1]} has no pending approval request"}
    if text.lower().startswith("/ultra_flow:"):
        return {"verdict": "pass"}  # another uf command (auto, next): not remarks on the plan
    words = re.findall(r"[\w-]+", text.lower())
    keys = {k: p["name"] for p in pending for k in (p["nonce"].lower(), p["name"].lower())}
    rest = [w for w in words if w not in keys]
    named = {keys[w] for w in words if w in keys}
    # ponytail: every other word must come from the phrase list, so "but", "remove", a wrong nonce or a request is remarks
    if "?" in text or not rest or len(rest) > 6 or not set(rest) <= VOCABULARY or not any(p in " ".join(rest) for p in PHRASES):
        return {"verdict": "fail", "reason": FEEDBACK}
    if len(named) == 1:
        return {"verdict": "pass", "approve": named.pop(), "by": "phrase"}
    if not named and len(pending) == 1 and not req.get("require_nonce"):
        return {"verdict": "pass", "approve": pending[0]["name"], "by": "phrase"}
    codes = ", ".join(f"`approve {p['nonce']}` for {p['name']}" for p in pending)
    return {"verdict": "fail", "reason": f"uf: not an approval yet: name the change, type {codes}, or run the approve command"}


def b1(req: dict) -> dict:
    from pathlib import Path

    from ultra_flow import project
    from ultra_flow.gates.b1 import check
    from ultra_flow.principles import config

    root = Path(req["project"])
    p = project.find(root)
    settings = config.read(p.state if p else root / project.STATE)
    return check(root, req["contract"], settings, req.get("phase", "build"))


def b5(req: dict) -> dict:
    from pathlib import Path

    from ultra_flow.gates.b5 import check

    contract = req["contract"]
    return check(Path(req["project"]), req.get("change") or contract["name"], contract, req.get("phase", "build"))


def a4(req: dict) -> dict:
    from pathlib import Path

    from ultra_flow.gates import a4

    root, contract = Path(req["project"]), req.get("contract") or {}
    name = req.get("change") or contract.get("name", "change")
    return a4.start(root, name) if req.get("phase") == "start" else a4.check(root, name, contract)


def b6(req: dict) -> dict:
    from pathlib import Path

    from ultra_flow.gates.b6 import check

    contract = req.get("contract") or {}
    return check(Path(req["project"]), req.get("change") or contract.get("name", "change"), contract)


def b8(req: dict) -> dict:
    from pathlib import Path

    from ultra_flow import project
    from ultra_flow.gates.b8 import check
    from ultra_flow.principles import config

    root = Path(req["project"])
    p = project.find(root)
    return check(root, req.get("contract") or {}, config.read(p.state if p else root / project.STATE))


def ponytail(req: dict) -> dict:
    from ultra_flow.ponytail import run

    return run(req)


def visual(req: dict) -> dict:
    from pathlib import Path

    from ultra_flow import visual as v

    change = req.get("change") or (req.get("contract") or {}).get("name")
    return v.check(Path(req["project"]), change) if change else {"verdict": "pass"}


def b3(req: dict) -> dict:
    from pathlib import Path

    from ultra_flow import project
    from ultra_flow.gates import scope
    from ultra_flow.gates.b3 import check

    root = Path(req["project"])
    p = project.find(root) or project.Project(root, root / project.STATE)
    contract = req["contract"]
    name = req.get("change") or contract.get("name", "change")
    return check(p, name, contract, req["task"], scope.changed(p, name))


def t13(req: dict) -> dict:
    from pathlib import Path

    from ultra_flow.gates.t13 import check

    return check(Path(req["project"]), req.get("contract") or {})


def tracker(req: dict) -> dict:
    from ultra_flow.tracker import run

    return run(req)


def _knowledge(layer: str):
    def provider(req: dict) -> dict:
        from ultra_flow.context import provide

        return provide(layer, req)

    return provider


BUILTINS = {"b3": b3, "a4": a4, "b1": b1, "b5": b5, "b6": b6, "approval-phrase": approval_phrase, "bootstrap": bootstrap, "next-check": next_check, "scope": scope, "approval": approval, "protected-state": protected_state, "artifact": artifact, "b8": b8, "t13": t13, "tracker": tracker, "visual": visual, "ponytail": ponytail}


def main(module_id: str) -> int:
    if module_id not in BUILTINS:
        print(json.dumps({"verdict": "fail", "reason": f"uf: no built-in module {module_id!r}"}))
        return 0
    print(json.dumps(BUILTINS[module_id](json.loads(sys.stdin.read() or "{}"))))
    return 0
BUILTINS |= {f"knowledge-{layer}": _knowledge(layer) for layer in ("project", "user", "context7", "obsidian", "bundle", "command", "mcp")}
