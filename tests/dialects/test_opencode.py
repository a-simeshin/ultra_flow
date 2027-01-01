"""Replay V2 plugin inputs through the same gate as the installed shim."""

import json
from pathlib import Path

import pytest

from ultra_flow import approval
from ultra_flow.hooks.dialects import opencode
from ultra_flow.hooks.runner import run

EVENTS = Path(__file__).with_name("opencode")
CHANGE = "demo-k3f9"


def recorded(tmp, scenario, name="PreToolUse"):
    text = (EVENTS / f"{scenario}-{name}.json").read_text()
    return json.loads(text.replace("@TMP@", json.dumps(str(tmp))[1:-1]))


@pytest.mark.parametrize(("scenario", "reason"), [("S1", "outside Files"), ("S2", "not approved"), ("S3", None), ("S5", "outside Files")])
def test_recorded_write(tmp, scenario, reason):
    state = tmp / "proj/.ultra_flow"
    if scenario != "S2":
        approval.request(state, CHANGE)
        approval.record(state, CHANGE, "command", "test")
    event = recorded(tmp, scenario)
    result = run("opencode", "PreToolUse", json.dumps(event))
    if reason is None:
        assert result is None
    else:
        assert result and result["hookSpecificOutput"]["permissionDecision"] == "deny"
        assert reason in result["hookSpecificOutput"]["permissionDecisionReason"]


def test_prompt_approves_pending_change(tmp):
    state = tmp / "proj/.ultra_flow"
    nonce = approval.request(state, CHANGE)["nonce"]
    event = recorded(tmp, "S4", "UserPromptSubmit")
    event["prompt"]["text"] = f"approve {nonce}"
    run("opencode", "UserPromptSubmit", json.dumps(event))
    assert approval.read(state, CHANGE)["status"] == "approved"


def test_skill_and_edit(tmp):
    event = recorded(tmp, "S1")
    event.update(tool="skill", input={"id": "example"})
    assert opencode.parse("PreToolUse", event).input["skill"] == "example"
    event.update(tool="edit", input={"path": "src/allowed.txt"})
    assert run("opencode", "PreToolUse", json.dumps(event))["hookSpecificOutput"]["permissionDecision"] == "deny"
