import hashlib
import json
import re
import subprocess
import tomllib
from pathlib import Path

import pytest

from ultra_flow import install, render


def invoke(project, *args):
    return subprocess.run(["uf", "-C", str(project), "install", "codex", *args], capture_output=True, text=True, check=False)


@pytest.mark.parametrize("user", [False, True])
def test_golden_install_tree(tmp_path, monkeypatch, user):
    home = tmp_path / "codex-home"
    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    root = home if user else tmp_path / ".codex"
    scope = "--global" if user else "--local"
    golden = {name: sha for sha, name in (line.split("  ") for line in (Path(__file__).parent / "golden/codex.txt").read_text().splitlines())}
    plan = invoke(tmp_path, scope, "--dry-run")
    assert plan.returncode == 0 and not root.exists()
    assert set(plan.stdout.splitlines()) == {str(root / name) for name in [*golden, install.MANIFEST]}
    files = install.plan("codex", root, False)
    assert json.loads(files.pop(install.MANIFEST)) == golden
    assert {name: hashlib.sha256(data).hexdigest() for name, data in files.items()} == golden
    for name, data in files.items():
        if name.endswith(".toml"):
            assert tomllib.loads(data.decode())["name"] == Path(name).stem
    if not user:
        assert invoke(tmp_path, scope).returncode == 0
        assert json.loads((root / install.MANIFEST).read_bytes()) == golden
        assert {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file() and p.name != install.MANIFEST} == files


def test_local_edits_survive_reinstall(tmp_path):
    assert invoke(tmp_path, "--local").returncode == 0
    hooks = tmp_path / ".codex/hooks.json"
    original = hooks.read_bytes()
    hooks.write_bytes(b"{}")
    assert invoke(tmp_path, "--local").returncode == 1
    assert hooks.read_bytes() == b"{}" and hooks.with_suffix(".json.new").read_bytes() == original
    assert invoke(tmp_path, "--local", "--force").returncode == 0
    assert hooks.read_bytes() == original


def test_write_matcher_and_deadlines():
    hooks = json.loads(render.render_all()["codex"]["hooks.json"])["hooks"]
    assert all(handler["timeout"] > 0 for groups in hooks.values() for group in groups for handler in group["hooks"])
    for kind in ("PreToolUse", "PostToolUse"):
        group, = hooks[kind]
        assert re.search(group["matcher"], "apply_patch")
        assert not any(re.search(group["matcher"], name) for name in ("Bash", "spawn_agent", "mcp__test__apply_patch"))
    handler = hooks["PreToolUse"][0]["hooks"][0]
    assert all("exit 2" in handler[key] for key in ("command", "commandWindows"))


@pytest.mark.parametrize(("shell", "field", "prefix"), [("bash", "commandWindows", "bash -c"), ("powershell", "command", "pwsh ")])
def test_configured_shell(tmp_path, shell, field, prefix):
    state = tmp_path / ".ultra_flow"
    state.mkdir()
    (state / "config.toml").write_text(f'shell = "{shell}"')
    assert invoke(tmp_path, "--local").returncode == 0
    hooks = json.loads((tmp_path / ".codex/hooks.json").read_bytes())["hooks"]
    assert hooks["PreToolUse"][0]["hooks"][0][field].startswith(prefix)


@pytest.mark.parametrize(("runtime", "event"), [("codex", "PreToolUse"), ("gemini", "BeforeTool")])
def test_watchdog_blocks_before_runtime_timeout(runtime, event):
    import sys

    code = """
import time
from ultra_flow import cli, runtimes
from ultra_flow.hooks import fast
runtimes.load = lambda _: {"hook_timeout_seconds": 2.05}
fast.main = lambda *_: time.sleep(10)
cli.main()
"""
    result = subprocess.run([sys.executable, "-c", code, "hook", runtime, event], capture_output=True, text=True, timeout=5, check=False)
    assert result.returncode == 2 and "timed out" in result.stderr


def test_invalid_manifest_preserves_installation(tmp_path):
    root = tmp_path / ".codex"
    root.mkdir()
    (root / install.MANIFEST).write_text("broken")
    result = invoke(tmp_path, "--local")
    assert result.returncode == 1 and install.MANIFEST in result.stderr
    assert not (root / "hooks.json").exists()


@pytest.mark.parametrize("runtime", ["codex", "gigacode"])
def test_hook_command_is_guarded_where_a_timeout_lets_writes_through(runtime):
    import sys

    code = f"""
import time
from ultra_flow import cli
from ultra_flow.hooks import fast
from ultra_flow import runtimes
runtimes.load = lambda _: {{"hook_timeout_seconds": 2.05}}
fast.main = lambda *_: time.sleep(10)
cli.main(["hook", "{runtime}", "PreToolUse"])
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=5, check=False)
    assert result.returncode == 2 and "timed out" in result.stderr
