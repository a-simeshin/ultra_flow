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
    assert set(live.RUNTIMES) == {"claude-code", "codex", "gemini", "gigacode", "hermes", "opencode", "qwen-code", "zcode"}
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


def test_opencode_uses_isolated_headless_runner(tmp_path, monkeypatch):
    import subprocess

    cwd = tmp_path / "outside"
    cwd.mkdir()
    monkeypatch.setitem(live.ENV, "OPENCODE_CONFIG", "unrelated.json")

    def capture(cmd, directory, env, *, stdin):
        assert cmd == live.live_command("opencode", tmp_path, "hello")
        assert directory == cwd and env["PWD"] == str(cwd.resolve())
        assert stdin == subprocess.DEVNULL and "OPENCODE_CONFIG" not in env
        for key in ("HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
            assert Path(env[key]).is_relative_to(tmp_path)
        assert (cwd / ".opencode/plugins/ultra-flow/index.js").is_file()
        return "ok"

    monkeypatch.setattr(live, "headless", capture)
    assert live.RUNTIMES["opencode"](tmp_path, tmp_path, "hello", cwd) == "ok"


@pytest.mark.parametrize("missing", [False, True])
def test_hermes_private_profile_and_recording(tmp_path, monkeypatch, missing):
    import json
    import subprocess

    cwd = tmp_path / "outside"
    cwd.mkdir()
    monkeypatch.setattr(live, "NO_UF", missing)
    monkeypatch.setattr(live, "ROOT", tmp_path)

    def capture(cmd, directory, env, *, stdin):
        assert cmd[:3] == ["hermes", "chat", "-q"] and directory == cwd
        assert stdin == subprocess.DEVNULL
        home = tmp_path / "runtime/.hermes"
        assert Path(env["HERMES_HOME"]) == home and Path(env["HOME"]) == tmp_path
        assert (home / "ultra_flow-manifest.json").is_file()
        assert (home / "plugins/ultra_flow/core-path").exists() is not missing
        event = {"hook_event_name": "pre_llm_call", "cwd": str(cwd.resolve())}
        Path(env["UF_SPY_LOG"]).write_text(json.dumps(event))
        return "ok"

    monkeypatch.setattr(live, "headless", capture)
    assert live.RUNTIMES["hermes"](tmp_path, tmp_path, "hello", cwd) == "ok"
    live.record("hermes", "S5", tmp_path)
    event = json.loads((tmp_path / "tests/dialects/hermes/S5-pre_llm_call.json").read_text())
    assert event["cwd"] == str(Path("@TMP@") / "outside")
