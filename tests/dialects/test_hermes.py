import json
import runpy
import sys
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest

from ultra_flow import approval, render
from ultra_flow.hooks.dialects import hermes
from ultra_flow.hooks.runner import run

EVENTS = Path(__file__).parent / "hermes"


def recorded(tmp, scenario, name="pre_tool_call"):
    text = (EVENTS / f"{scenario}-{name}.json").read_text()
    return json.loads(text.replace("@TMP@", json.dumps(str(tmp))[1:-1]))


def decide(event):
    return run("hermes", event["hook_event_name"], json.dumps(event))


@pytest.mark.parametrize("scenario", ["S1", "S2", "S3", "S5"])
def test_write_gate(tmp, scenario):
    if scenario != "S2":
        state = tmp / "proj/.ultra_flow"
        approval.request(state, "demo-k3f9")
        approval.record(state, "demo-k3f9", "command", "test")
    event = recorded(tmp, scenario)
    assert event["tool_name"] == "write_file"
    result = decide(event)
    if scenario == "S3":
        assert result is None
    else:
        assert result and result["action"] == "block"
        assert ("not approved" if scenario == "S2" else "outside Files") in result["message"]


def test_prompt_context_once_and_never_for_children(tmp):
    slots = tmp / "proj/.ultra_flow/slots"
    slots.mkdir()
    (slots / "session.bootstrap.md").write_text("Verification marker: UF-MARK-7Q2Z\n")
    event = recorded(tmp, "S4", "pre_llm_call")
    assert decide({**event, "parent_session_id": "parent"}) is None
    assert "UF-MARK-7Q2Z" in decide(event)["context"]
    assert decide(event) is None


def test_patch_and_skill(tmp):
    event = recorded(tmp, "S1")
    edit = {**event, "tool_name": "patch"}
    assert "not approved" in decide(edit)["message"]
    assert decide({**edit, "args": {"path": "plan.md", "patch": "*** Begin Patch"}})["action"] == "block"
    assert decide({**edit, "args": None})["action"] == "block"
    skill = hermes.parse("pre_tool_call", {**event, "tool_name": "skill_view", "args": {"name": "demo"}})
    assert skill.tool == "skill" and skill.input["skill"] == "demo"


def test_plugin_filters_tools_and_fails_closed(monkeypatch, tmp):
    plugin = runpy.run_path(str(render.adapters_dir() / "hermes/__init__.py"))
    hooks = {}
    ctx = SimpleNamespace(register_hook=hooks.__setitem__, register_skill=lambda *_: None)
    plugin["register"](ctx)
    assert set(hooks) == {"pre_llm_call", "pre_tool_call"}
    assert all(0 < spec["timeout"] <= 10 for spec in plugin["HOOKS"].values())
    assert set(plugin["HOOKS"]["pre_tool_call"]["tools"]) == {"write_file", "patch", "skill_view", "terminal"}
    for tool in ("terminal", "read_file", "delegate_task"):
        assert hooks["pre_tool_call"](tool_name=tool) is None
    monkeypatch.setitem(sys.modules, "agent.runtime_cwd", SimpleNamespace(scoped_session_cwd=lambda: "."))
    monkeypatch.setitem(sys.modules, "tools.terminal_tool", SimpleNamespace(tool_session_cwd=lambda _: str(tmp / "proj")))
    call = hooks["pre_tool_call"]
    assert "not approved" in call(tool_name="write_file", args={"path": "src/allowed.txt"})["message"]

    def crash(*_):
        raise ImportError("missing core")

    namespace = plugin["callback"].__globals__
    monkeypatch.setitem(namespace, "dispatch", crash)
    assert call(tool_name="write_file")["action"] == "block"
    assert call(tool_name="terminal", args={"command": "ls"}) is None  # shell is best effort: a crash lets it run
    assert hooks["pre_llm_call"]() is None

    blocked = Event()
    monkeypatch.setitem(namespace, "dispatch", lambda *_: blocked.wait(1))
    plugin["HOOKS"]["pre_tool_call"]["timeout"] = 0.01
    try:
        assert call(tool_name="patch")["action"] == "block"
    finally:
        blocked.set()


def test_recorded_terminal_is_denied_under_the_infra_profile(tmp):
    profile = tmp / "proj/.ultra_flow/profiles/infra"
    profile.mkdir(parents=True)
    (profile / "profile.toml").write_text('name = "infra"\nproduct = ["**/*.tf"]\ndeny_commands = ["terraform apply"]\n')
    (tmp / "proj/.ultra_flow/config.toml").write_text('profile = "infra"\n')
    event = recorded(tmp, "P1")
    assert event["tool_name"] == "terminal"
    assert "the human runs it" in decide(event)["message"]
    assert decide({**event, "args": {"command": "terraform plan"}}) is None
