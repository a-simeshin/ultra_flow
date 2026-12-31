import pytest
from test_hook import event, run

from ultra_flow import journal

NAME = "demo-k3f9"


@pytest.fixture
def turn(tmp, monkeypatch):
    """A turn started by a human prompt in the fixture project; the session cache lives in tmp."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp / "cache"))
    prompt = event("claude-code-S1-UserPromptSubmit-prompt.json", tmp)
    run("claude-code", "UserPromptSubmit", prompt)
    return tmp


def stop(tmp, message, active=False, runtime="claude-code"):
    e = event(f"{runtime}-S4-Stop-end.json", tmp)
    e |= {"session_id": event("claude-code-S1-UserPromptSubmit-prompt.json", tmp)["session_id"],
          "last_assistant_message": message, "stop_hook_active": active}
    return run(runtime, "Stop", e)


def test_state_moved_without_the_block_asks_for_it(turn):
    journal.append(turn / "proj/.ultra_flow", NAME, "approved")
    out = stop(turn, "Approved, building next.")
    assert out["decision"] == "block"
    assert "**Next**" in out["reason"] and "I continue with the build for demo-k3f9" in out["reason"]


def test_block_present_says_nothing(turn):
    journal.append(turn / "proj/.ultra_flow", NAME, "approved")
    assert stop(turn, "Approved.\n\n**Next**\nNothing needed.") is None


def test_already_continued_says_nothing(turn):
    journal.append(turn / "proj/.ultra_flow", NAME, "approved")
    assert stop(turn, "Approved.", active=True) is None


def test_state_unchanged_says_nothing(turn):
    assert stop(turn, "Just an answer.") is None


def test_empty_follow_up_prompt_keeps_the_turn_start(turn):
    """GigaCode sends an empty UserPromptSubmit after tool results; it must not reset the turn."""
    journal.append(turn / "proj/.ultra_flow", NAME, "approved")
    empty = event("gigacode-S1-UserPromptSubmit-empty.json", turn)
    empty["session_id"] = event("claude-code-S1-UserPromptSubmit-prompt.json", turn)["session_id"]
    run("gigacode", "UserPromptSubmit", empty)
    assert stop(turn, "Approved.", runtime="gigacode")["decision"] == "block"


def test_module_off_says_nothing(turn):
    (turn / "proj/.ultra_flow/config.toml").write_text('[modules.next-check]\nmode = "off"\n')
    journal.append(turn / "proj/.ultra_flow", NAME, "approved")
    assert stop(turn, "Approved.") is None
