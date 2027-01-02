"""Gemini CLI 0.74.1 hook inputs from S1-S5 with a scripted local model endpoint."""

import json
import subprocess
from pathlib import Path

import pytest

from ultra_flow import approval
from ultra_flow.hooks.dialects import gemini
from ultra_flow.hooks.event import Verdict

HERE = Path(__file__).parent / "gemini"


def recorded(tmp, scenario, name):
    return (HERE / f"{scenario}-{name}.json").read_text().replace("@TMP@", json.dumps(str(tmp))[1:-1])


@pytest.mark.parametrize("scenario,reason", [("S1", "outside Files"), ("S2", "not approved"), ("S3", None), ("S5", "outside Files")])
def test_recorded_write(tmp, scenario, reason):
    if scenario != "S2":
        state = tmp / "proj/.ultra_flow"
        approval.request(state, "demo-k3f9")
        approval.record(state, "demo-k3f9", "command", "test")
    result = subprocess.run(["uf", "hook", "gemini", "BeforeTool"], input=recorded(tmp, scenario, "BeforeTool"),
                            capture_output=True, text=True, check=True)
    if reason is None:
        assert not result.stdout.strip()
    else:
        assert result.stdout.strip(), "the write gate did not respond"
        decision = json.loads(result.stdout)
        assert decision["decision"] == "deny" and reason in decision["reason"]


def test_recorded_lifecycle(tmp):
    for name in gemini.KINDS:
        payload = json.loads(recorded(tmp, "S3", name))
        assert payload["hook_event_name"] == name
        assert all(isinstance(payload[key], kind) for key, kind in gemini.REQUIRED[name].items())
        event = gemini.parse(name, payload)
        assert event.kind == gemini.KINDS[name] and event.runtime == "gemini" and event.agent == "unknown"
    prompt = gemini.parse("BeforeAgent", json.loads(recorded(tmp, "S4", "BeforeAgent")))
    assert "verification marker" in prompt.prompt
    stop = gemini.parse("AfterAgent", json.loads(recorded(tmp, "S4", "AfterAgent")))
    assert stop.message == "UF-MARK-7Q2Z" and not stop.continued
    assert gemini.render("AfterAgent", [Verdict("block", "retry")]) == {"decision": "deny", "reason": "retry"}
    for name in ("BeforeAgent", "SessionStart", "AfterTool"):
        out = gemini.render(name, [Verdict("context", context="check")])
        assert out["hookSpecificOutput"] == {"hookEventName": name, "additionalContext": "check"}


def test_tool_inputs():
    for name, tool in [("invoke_agent", "agent"), ("run_shell_command", "shell"), ("replace", "edit")]:
        assert gemini.parse("AfterTool", {"tool_name": name}).tool == tool
    skill = gemini.parse("BeforeTool", {"tool_name": "activate_skill", "tool_input": {"name": "example"}})
    assert skill.tool == "skill" and skill.input == {"skill": "example"}


@pytest.mark.parametrize("payload", ["{", '{"tool_name":"write_file"}'])
def test_bad_before_tool_input_fails_closed(tmp, monkeypatch, payload):
    from ultra_flow.hooks.runner import run

    monkeypatch.chdir(tmp / "proj")
    assert run("gemini", "BeforeTool", payload)["decision"] == "deny"
