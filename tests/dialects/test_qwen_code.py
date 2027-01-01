import hashlib
import json
import re
import subprocess
from pathlib import Path

import pytest

from ultra_flow import approval, install, render, runtimes
from ultra_flow.hooks import dialects

RUNTIME = "qwen-code"
HERE = Path(__file__).parent


@pytest.mark.parametrize("scenario,reason", [("S1", "outside Files"), ("S2", "not approved"), ("S3", None), ("S5", "outside Files")])
def test_recorded_write(tmp, scenario, reason):
    if scenario != "S2":
        state = tmp / "proj/.ultra_flow"
        approval.request(state, "demo-k3f9")
        approval.record(state, "demo-k3f9", "command", "test")
    payload = (HERE / RUNTIME / f"{scenario}-PreToolUse.json").read_text().replace("@TMP@", json.dumps(str(tmp))[1:-1])
    result = subprocess.run(["uf", "hook", RUNTIME, "PreToolUse"], input=payload, capture_output=True, text=True, check=True)
    if reason is None:
        assert not result.stdout.strip()
    else:
        assert result.stdout.strip(), "the write gate did not respond"
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        assert decision["permissionDecision"] == "deny"
        assert reason in decision["permissionDecisionReason"]


def test_qwen_tool_filter_and_failure_policy():
    hooks = json.loads(render.render_all()[RUNTIME]["settings.json"])["hooks"]
    for event, groups in hooks.items():
        for group in groups:
            for hook in group["hooks"]:
                assert hook["command"] == "uf" and hook["args"] == ["hook", RUNTIME, event]
                assert hook["timeout"] == (30 if event == "PostToolUse" else 10)
    pre, shell = hooks["PreToolUse"]
    assert pre["hooks"][0]["onFailure"] == "block"
    # profile deny_commands need shell commands (live P1); a shell hook that fails does not block the command
    assert re.search(shell["matcher"], "run_shell_command") and "onFailure" not in shell["hooks"][0]
    assert any(re.search(g["matcher"], "agent") for g in hooks["PostToolUse"]), "the subagent check (live S6)"
    for name in ("write_file", "edit", "notebook_edit", "skill"):
        assert re.search(pre["matcher"], name)
        event = dialects.get(RUNTIME).parse("PreToolUse", {"tool_name": name, "agent_id": "sub1"})
        assert event.runtime == RUNTIME and event.agent == "sub"
        assert event.tool == ("write" if name == "write_file" else name)
    for name in ("run_shell_command", "agent", "read_file", "credit", "mcp__other__write_file"):
        assert not re.search(pre["matcher"], name)


@pytest.mark.parametrize("local", [True, False])
def test_install_tree(tmp, monkeypatch, local):
    home = tmp / "isolated"
    monkeypatch.setenv("QWEN_HOME", str(home))
    proj = tmp / "proj"
    root = proj / ".qwen" if local else home
    cmd = ["uf", "-C", str(proj), "install", RUNTIME, "--local" if local else "--global"]
    dry = subprocess.run([*cmd, "--dry-run"], capture_output=True, text=True, check=True)
    assert not root.exists()
    files = install.plan(RUNTIME, install.destination(runtimes.load(RUNTIME), proj, local), False)
    assert set(dry.stdout.splitlines()) == {str(root / name) for name in files}
    if local:
        subprocess.run(cmd, check=True)
        files = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    manifest = json.loads(files.pop(install.MANIFEST))
    assert manifest == {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    assert "".join(f"{sha}  {name}\n" for name, sha in sorted(manifest.items())) == (HERE.parent / "golden/qwen-code.txt").read_text()


def test_preserve_settings_and_edits(tmp):
    proj = tmp / "proj"
    root = proj / ".qwen"
    root.mkdir()
    config = root / "settings.json"
    config.write_text('{"model": {"name": "mine"}, "hooks": {"Stop": [{"hooks": []}]}}')
    cmd = ["uf", "-C", str(proj), "install", RUNTIME, "--local"]
    for _ in range(2):
        subprocess.run(cmd, check=True)
    settings = json.loads(config.read_text())
    assert settings["model"]["name"] == "mine" and len(settings["hooks"]["Stop"]) == 2
    edited = root / "commands/uf-next.md"
    edited.write_text("custom")
    assert subprocess.run(cmd, check=False).returncode == 1
    assert edited.read_text() == "custom"
