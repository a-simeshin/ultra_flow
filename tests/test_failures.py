import json
import subprocess

import pytest
from test_hook import event

from ultra_flow import journal
from ultra_flow import next as next_
from ultra_flow.hooks import runner
from ultra_flow.project import Project

SECRET = "SECRET-CONTENT-7Z"
NAME = "demo-k3f9"


def boom(*_):
    raise RuntimeError("module exploded")


def write_event(tmp):
    e = event("claude-code-S1-PreToolUse-Write.json", tmp)
    e["tool_input"]["content"] = SECRET
    return e


def read_event(tmp):
    e = event("claude-code-S1-PreToolUse-Write.json", tmp)
    return e | {"tool_name": "Read", "tool_input": {"file_path": e["tool_input"]["file_path"]}}


def hook(e):
    return runner.run("claude-code", "PreToolUse", json.dumps(e))


@pytest.fixture
def crashing_scope(monkeypatch):
    monkeypatch.setitem(runner.GATES, "pre_tool", [boom])


def test_a_crashing_module_denies_a_write_with_an_id_and_logs_no_input(tmp, crashing_scope):
    reason = hook(write_event(tmp))["hookSpecificOutput"]["permissionDecisionReason"]
    error_id = reason.split("internal error ", 1)[1][:8]
    log = tmp / f"proj/.ultra_flow/runs/errors/{error_id}.log"
    assert log.is_file() and f"see .ultra_flow/runs/errors/{error_id}.log" in reason and "ULTRA_FLOW=off" in reason
    text = log.read_text()
    assert "RuntimeError" in text and "runtime: claude-code" in text and "tool: write" in text
    assert SECRET not in text and "src/forbidden.txt" not in text


def test_the_same_crash_on_a_read_says_nothing(tmp, crashing_scope):
    assert hook(read_event(tmp)) is None
    assert hook(write_event(tmp))["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_ultra_flow_off_lets_writes_through_and_records_them(tmp, crashing_scope, monkeypatch):
    monkeypatch.setenv("ULTRA_FLOW", "off")
    assert hook(write_event(tmp)) is None
    last = journal.read(tmp / "proj/.ultra_flow", NAME)[-1]
    assert (last["event"], last["tool"], last["path"]) == ("ultra_flow_off", "write", "src/forbidden.txt")
    assert "Weakened guarantees: ULTRA_FLOW=off (1 ungated writes)" in next_.render(Project(tmp / "proj", tmp / "proj/.ultra_flow"), NAME)
    assert hook(read_event(tmp)) is None and journal.read(tmp / "proj/.ultra_flow", NAME)[-1] == last


def test_three_identical_failures_propose_uf_bug_and_the_draft_has_no_input(tmp, crashing_scope):
    for _ in range(3):
        hook(write_event(tmp))
    proj = str(tmp / "proj")
    nxt = subprocess.run(["uf", "-C", proj, "next"], capture_output=True, text=True, check=True).stdout
    assert "3 times in a row" in nxt and "uf bug --error" in nxt
    prompt = event("claude-code-S1-UserPromptSubmit-prompt.json", tmp)["prompt"]
    draft = subprocess.run(["uf", "-C", proj, "bug"], capture_output=True, text=True, check=True).stdout
    assert "uf internal error" in draft and "gh issue create --repo a-simeshin/ultra_flow" in draft
    assert SECRET not in draft and prompt not in draft


def test_two_failures_do_not_propose_uf_bug(tmp, crashing_scope):
    for _ in range(2):
        hook(write_event(tmp))
    nxt = subprocess.run(["uf", "-C", str(tmp / "proj"), "next"], capture_output=True, text=True, check=True).stdout
    assert "uf bug" not in nxt
