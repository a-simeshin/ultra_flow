import json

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
