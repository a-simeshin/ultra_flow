import json
import re

import pytest
from test_hook import event, run

from ultra_flow.modules import builtins

PROMPT = "claude-code-S1-UserPromptSubmit-prompt.json"


def context(out):
    return (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


@pytest.fixture
def slot(tmp):
    path = tmp / "proj/.ultra_flow/slots/session.bootstrap.md"
    path.parent.mkdir(parents=True)
    path.write_text("Verification marker: UF-MARK-TEST\n")
    return path


def test_first_prompt_only_then_again_after_compact(tmp, slot):
    prompt = event(PROMPT, tmp)
    first = context(run("claude-code", "UserPromptSubmit", prompt))
    assert "ultra_flow is active in" in first and "demo-k3f9 (grooming)" in first and "UF-MARK-TEST" in first
    assert prompt["session_id"] in first
    assert "UF-MARK-TEST" not in context(run("claude-code", "UserPromptSubmit", prompt))
    start = {k: prompt[k] for k in ("session_id", "cwd")} | {"hook_event_name": "SessionStart", "source": "startup"}
    assert run("claude-code", "SessionStart", start) is None
    assert "UF-MARK-TEST" in context(run("claude-code", "SessionStart", start | {"source": "compact"}))


def test_never_for_a_subagent(tmp, slot):
    assert "UF-MARK-TEST" not in context(run("claude-code", "UserPromptSubmit", event(PROMPT, tmp) | {"agent_id": "a1"}))


def test_never_outside_a_uf_project(tmp, slot):
    assert run("claude-code", "UserPromptSubmit", event(PROMPT, tmp) | {"cwd": str(tmp / "home")}) is None


def test_empty_gigacode_follow_up_does_not_take_the_first_injection(tmp, slot):
    empty = event("gigacode-S1-UserPromptSubmit-empty.json", tmp)
    assert run("gigacode", "UserPromptSubmit", empty) is None
    assert "UF-MARK-TEST" in context(run("gigacode", "UserPromptSubmit", event("gigacode-S1-UserPromptSubmit-prompt.json", tmp)))


def test_bootstrap_stays_under_600_tokens(tmp):
    """The template with the longest realistic state: two open changes, one of them building."""
    proj = tmp / "proj"
    contract = json.loads((proj / ".ultra_flow/changes/demo-k3f9/contract.json").read_text())
    for name in ("export-rows-a1b2", "import-rows-c3d4"):
        (proj / f".ultra_flow/changes/{name}").mkdir()
        (proj / f".ultra_flow/changes/{name}/contract.json").write_text(json.dumps(contract | {"name": name}))
    (proj / ".ultra_flow/changes/export-rows-a1b2/journal.jsonl").write_text('{"at": "x", "event": "task_start", "task": "1"}\n')
    out = builtins.bootstrap({"project": str(proj), "event": {"session_id": "0" * 36}})
    assert out["verdict"] == "pass" and len(out["context"]) <= builtins.BOOTSTRAP_LIMIT == 2400


SEVEN = [".planning", "docs/agents", "openspec", "docs/superpowers", ".impeccable"]
SKILLS = [".claude/skills/ponytail/SKILL.md", ".claude/skills/diagram-design/SKILL.md"]
IMPERATIVE = re.compile(r"\b(MUST|IMMEDIATELY|ALWAYS|NEVER|CRITICAL|IMPORTANT)\b|ignore (all )?previous|you are now", re.IGNORECASE)


def all_seven(proj):
    for d in SEVEN:
        (proj / d).mkdir(parents=True, exist_ok=True)
    for f in SKILLS:
        (proj / f).parent.mkdir(parents=True, exist_ok=True)
        (proj / f).write_text("---\nname: x\n---\n")


def test_the_crosswalk_of_all_seven_frameworks_fits_600_tokens_and_states_facts(tmp):
    proj = tmp / "proj"
    all_seven(proj)
    text = builtins.bootstrap({"project": str(proj), "event": {"session_id": "0" * 36}})["context"]
    assert "Other frameworks here: diagram-design, gsd-core, impeccable, matt-pocock-skills, openspec, ponytail, superpowers." in text
    assert "writing-plans; build: " in text and "systematic-debugging (build)" in text
    assert len(text) / 4 <= 600
    assert not IMPERATIVE.search(text), IMPERATIVE.search(text)


def test_compact_reinjects_the_crosswalk(tmp, slot):
    all_seven(tmp / "proj")
    prompt = event(PROMPT, tmp)
    run("claude-code", "UserPromptSubmit", prompt)
    start = {k: prompt[k] for k in ("session_id", "cwd")} | {"hook_event_name": "SessionStart", "source": "compact"}
    assert "Other frameworks here:" in context(run("claude-code", "SessionStart", start))


def test_approval_and_progress_are_not_keyed_by_session(tmp):
    prompt = event(PROMPT, tmp)
    state = tmp / "proj/.ultra_flow"
    from ultra_flow import approval

    approval.request(state, "demo-k3f9")
    run("claude-code", "UserPromptSubmit", prompt | {"prompt": "lgtm"})
    assert approval.check(state, "demo-k3f9") is None  # survives a clear: no session is needed to read it
    sid = prompt["session_id"]
    for path in state.rglob("*"):
        assert sid not in path.name
        if path.suffix in (".json", ".jsonl"):
            for line in path.read_text().splitlines() if path.suffix == ".jsonl" else [path.read_text()]:
                assert not any(k == sid for k in _keys(json.loads(line)))


def _keys(data):
    if isinstance(data, dict):
        for k, v in data.items():
            yield k
            yield from _keys(v)
    elif isinstance(data, list):
        for v in data:
            yield from _keys(v)
