"""Outside a uf project every hook event passes through: no output, whatever the event and dialect."""

import json
from pathlib import Path

import pytest

from ultra_flow.hooks import runner

EVENTS = Path(__file__).parent / "dialects"
KINDS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"]
WRITE = {"claude-code": "Write", "gigacode": "write_file"}


def recorded(runtime: str, kind: str) -> str:
    """A recorded event of this kind, or a minimal one where the runtime's recordings lack it."""
    found = sorted(f for f in (EVENTS / runtime).glob(f"*-{kind}*.json") if not f.name.endswith(".expected.json"))
    if found:
        return found[0].read_text()
    return json.dumps({"session_id": "s1", "cwd": "@TMP@/proj", "hook_event_name": kind, "prompt": "hello", "source": "startup",
                       "tool_name": WRITE[runtime], "tool_input": {"file_path": "@TMP@/proj/src/forbidden.txt", "content": "x"},
                       "tool_response": {}, "stop_hook_active": False, "last_assistant_message": "done"})


@pytest.mark.parametrize("runtime", ["claude-code", "gigacode"])
@pytest.mark.parametrize("kind", KINDS)
def test_no_uf_project_means_no_output(runtime, kind, tmp_path, monkeypatch):
    (tmp_path / "proj/src").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "proj")
    text = recorded(runtime, kind).replace("@TMP@", json.dumps(str(tmp_path))[1:-1])
    assert runner.run(runtime, kind, text) is None
    assert not (tmp_path / "proj/.ultra_flow").exists()
