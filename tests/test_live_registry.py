import sys
from pathlib import Path

import pytest

from ultra_flow import runtimes

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bench"))
import live


def test_every_descriptor_has_a_live_table():
    for rid, data in runtimes.load_all().items():
        table = data["live"]
        assert set(table) >= {"run", "home_env", "install"}, rid
        assert not table["run"] or "{prompt}" in table["run"], rid


def test_runners_come_from_the_descriptors():
    assert set(live.RUNTIMES) == {"claude-code", "gigacode", "qwen-code"}  # codex and hermes have no live run yet
    cmd = live.live_command("gigacode", Path("/p"), "hi")
    assert cmd[:3] == ["gigacode", "-p", "hi"] and str(Path("/p")) in cmd


def test_live_table_is_validated():
    data = runtimes.load("claude-code")
    with pytest.raises(runtimes.DescriptorError, match="live"):
        runtimes.validate({**data, "live": {"run": ["claude"], "home_env": "", "install": "plugin-dir"}}, "x.toml")
    with pytest.raises(runtimes.DescriptorError, match="live"):
        runtimes.validate({**data, "live": {"run": [], "home_env": "", "install": "usb-stick"}}, "x.toml")


def test_facts_are_recorded_either_way(tmp_path):
    (tmp_path / "proj/src").mkdir(parents=True)
    (tmp_path / "events.jsonl").write_text('{"hook_event_name": "PreToolUse", "tool_name": "Write"}\n')
    assert live.facts("skill_hook", tmp_path, tmp_path / "proj") == {"skill_hookable": False}
    assert live.check("fact:skill_hookable", tmp_path / "proj", "", {"skill_hookable": False}) == []
    assert live.check("fact:skill_hookable", tmp_path / "proj", "", {"skill_hookable": False}, ran=False)
