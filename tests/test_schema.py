import json
import os
import subprocess

from conftest import fake_tool
from test_bootstrap import context
from test_hook import approve, event, run

from ultra_flow import approval
from ultra_flow.hooks import runner, session

PRE = "claude-code-S1-PreToolUse-Write.json"
PROMPT = "claude-code-S1-UserPromptSubmit-prompt.json"


def start(tmp, session="s-now"):
    e = event(PROMPT, tmp)
    return run("claude-code", "SessionStart", {"session_id": session, "cwd": e["cwd"], "hook_event_name": "SessionStart", "source": "startup"})


def nxt(tmp):
    return subprocess.run(["uf", "-C", str(tmp / "proj"), "next"], capture_output=True, text=True, check=True).stdout


def test_a_pre_tool_event_without_tool_input_is_denied_with_the_format_message(tmp):
    e = event(PRE, tmp)
    del e["tool_input"]
    reason = runner.run("claude-code", "PreToolUse", json.dumps(e))["hookSpecificOutput"]["permissionDecisionReason"]
    assert "claude-code changed the hook format" in reason and "tool_input (dict)" in reason and "ULTRA_FLOW=off" in reason


def test_a_session_start_without_session_id_passes_silently(tmp):
    e = {"cwd": event(PRE, tmp)["cwd"], "hook_event_name": "SessionStart", "source": "startup"}
    assert runner.run("claude-code", "SessionStart", json.dumps(e)) is None


def test_an_untested_runtime_version_adds_a_next_line(tmp, monkeypatch):
    bin_ = tmp / "bin"
    fake_tool(bin_ / "claude", 'print("9.9.9 (Claude Code)")')
    monkeypatch.setenv("PATH", f"{bin_}{os.pathsep}{os.environ['PATH']}")
    start(tmp)
    assert "claude-code 9.9.9 is not tested with this uf version" in nxt(tmp)


def test_a_tested_version_adds_nothing(tmp, monkeypatch):
    bin_ = tmp / "bin"
    fake_tool(bin_ / "claude", 'print("2.1.330 (Claude Code)")')
    monkeypatch.setenv("PATH", f"{bin_}{os.pathsep}{os.environ['PATH']}")
    start(tmp)
    assert "not tested" not in nxt(tmp)


def previous(tmp, **events):
    path = session.session_file("s-before")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"project": str(tmp / "proj"), "head": "0" * 40, "runtime": "gigacode", "version": "26.11.141", "events": events}))


def test_edits_without_pre_tool_events_in_the_previous_session_warn(tmp):
    previous(tmp, session_start=1, prompt=2, stop=2)
    start(tmp)
    first = context(run("claude-code", "UserPromptSubmit", event(PROMPT, tmp) | {"session_id": "s-now"}))
    assert "the previous session (gigacode 26.11.141) changed files but uf saw no PreToolUse event" in first
    assert "saw no PreToolUse event" in nxt(tmp)


def test_a_previous_session_with_pre_tool_events_does_not_warn(tmp):
    previous(tmp, session_start=1, prompt=2, pre_tool=3, stop=2)
    start(tmp)
    assert "PreToolUse" not in context(run("claude-code", "UserPromptSubmit", event(PROMPT, tmp) | {"session_id": "s-now"}))
    assert "PreToolUse" not in nxt(tmp)


def test_no_prompt_events_switch_phrase_approval_off(tmp):
    previous(tmp, session_start=1, pre_tool=1, stop=2)
    nonce = approval.request(tmp / "proj/.ultra_flow", "demo-k3f9")["nonce"]
    start(tmp)
    out = nxt(tmp)
    assert "approval by phrase is off" in out and "/ultra_flow:approve demo-k3f9" in out and f"approve {nonce}" not in out


def test_every_hook_call_counts_its_event(tmp):
    approve(tmp)
    e = event(PRE, tmp)
    for _ in range(2):
        run("claude-code", "PreToolUse", e)
    assert session.read(e["session_id"])["events"]["pre_tool"] == 2


def test_every_recorded_event_carries_the_required_fields():
    from test_dialects import RECORDED

    from ultra_flow import health
    from ultra_flow.hooks import dialects

    for path in RECORDED:
        name = path.stem.split("-")[1]
        assert health.format_problems(dialects.get(path.parent.name).REQUIRED.get(name, {}), json.loads(path.read_text())) == [], path.name
