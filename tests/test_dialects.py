import json
from dataclasses import asdict
from pathlib import Path

import pytest

from ultra_flow.hooks import dialects
from ultra_flow.hooks.event import Verdict
from ultra_flow.hooks.runner import run

DIR = Path(__file__).parent / "dialects"
RECORDED = sorted(f for f in DIR.glob("*/*.json") if not f.name.endswith(".expected.json"))


@pytest.mark.parametrize("path", RECORDED, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_recorded_event_parses_to_expected(path):
    expected = path.with_name(path.stem + ".expected.json")
    assert expected.exists(), f"{path} needs {expected.name}"
    event = asdict(dialects.get(path.parent.name).parse(path.stem.split("-")[1], json.loads(path.read_text())))
    event.pop("raw")
    assert event == json.loads(expected.read_text())


def test_names_differ_but_canonical_tools_match():
    cc = dialects.get("claude-code").parse("PreToolUse", {"tool_name": "Write", "tool_input": {}})
    gc = dialects.get("gigacode").parse("PreToolUse", {"tool_name": "write_file", "tool_input": {}})
    assert cc.tool == gc.tool == "write"
    assert dialects.get("claude-code").parse("PreToolUse", {"tool_name": "Write", "agent_id": "a1"}).agent == "sub"


@pytest.mark.parametrize("runtime", ["claude-code", "gigacode"])
@pytest.mark.parametrize("name", ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"])
def test_render_never_allows_or_rewrites_input(runtime, name):
    verdicts = [Verdict("deny", "no"), Verdict("context", context="ctx"), Verdict("allow", "yes")]
    out = json.dumps(dialects.get(runtime).render(name, verdicts))
    assert '"allow"' not in out and "updatedInput" not in out


@pytest.mark.parametrize("path", RECORDED, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_recorded_events_never_render_allow(path, tmp_path):
    out = json.dumps(run(path.parent.name, path.stem.split("-")[1], path.read_text().replace("@TMP@", json.dumps(str(tmp_path))[1:-1])))
    assert '"allow"' not in out and "updatedInput" not in out


def test_unreadable_event_fails_closed_on_pre_tool_inside_a_uf_project(tmp, monkeypatch):
    monkeypatch.chdir(tmp / "home")
    assert run("claude-code", "PreToolUse", "{not json") is None, "outside a uf project nothing is gated"
    monkeypatch.chdir(tmp / "proj")
    assert run("claude-code", "PreToolUse", "{not json")["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert run("claude-code", "SessionStart", "{not json") is None
