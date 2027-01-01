import io
import json
import os
import socket
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from unittest.mock import Mock

import pytest

from ultra_flow import cli, health, journal, packs, state, update
from ultra_flow import update_sources as sources
from ultra_flow.hooks import runner


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    for key in ("CI", "UF_OFFLINE", "UV_OFFLINE", "CLAUDE_CODE_REMOTE", "CODESPACES", "REMOTE_CONTAINERS"):
        monkeypatch.delenv(key, raising=False)
    directory = tmp_path / ".ultra_flow"
    directory.mkdir()
    (tmp_path / "dist").mkdir()
    (directory / "config.toml").write_text('uf_version = ">=0.1,<0.2"\n[update]\nsource = "dist"\n')
    return directory


def wheel(repo, release, notes=None):
    path = repo.parent / "dist" / f"ultra_flow-{release}-py3-none-any.whl"
    info = f"ultra_flow-{release}.dist-info"
    package = Path(update.__file__).parent
    with zipfile.ZipFile(path, "w") as archive:
        for file in package.rglob("*"):
            if file.is_file() and file.suffix in (".py", ".toml") and file != package / "__init__.py":
                archive.write(file, file.relative_to(package.parent).as_posix())
        archive.writestr("ultra_flow/__init__.py", f'__version__ = "{release}"\n')
        archive.writestr("ultra_flow/CHANGELOG.md", notes or f"Fixes in {release}")
        archive.writestr(f"{info}/METADATA", f"Metadata-Version: 2.1\nName: ultra-flow\nVersion: {release}\n")
        archive.writestr(f"{info}/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        archive.writestr(f"{info}/entry_points.txt", "[console_scripts]\nuf = ultra_flow.cli:main\n")
        record = f"{info}/RECORD"
        archive.writestr(record, "".join(f"{name},,\n" for name in [*archive.namelist(), record]))
    return path


def command(repo, *args):
    return cli.main(["-C", str(repo.parent), "update", *args])


@pytest.mark.parametrize(("value", "spec", "ok"), [
    ("1.10", ">1.9, <=1.10.0", True), ("1.0", "==1", True), ("2", "<2", False),
    ("1.4", ">1.4.0", False), ("1.5", "~=1.4", True), ("2", "~=1.4", False),
    ("1.4.10", "~=1.4.2", True), ("1.5", "~=1.4.2", False), ("1.4.1", "~=1.4.2", False),
])
def test_range(value, spec, ok):
    assert sources.matches(value, spec) is ok


@pytest.mark.parametrize("spec", ["", "~=1", ">=2,broken", "1.2", ">=1.2rc1"])
def test_invalid_range_fails_closed(spec):
    with pytest.raises(ValueError):
        sources.matches("1.2", spec)


def test_team_range_and_changelog(repo, monkeypatch, capsys):
    for v in ("0.1.2", "0.1.10", "0.2.0", "1.0.0"):
        wheel(repo, v)
    installed = []

    def install(path):
        assert "Fixes in 0.1.10" in capsys.readouterr().out
        installed.append(path.name)

    monkeypatch.setattr(update, "install", install)
    assert command(repo) == 0
    assert command(repo, "--to", "1.0.0") == 1
    assert "outside uf_version" in capsys.readouterr().err
    assert installed == ["ultra_flow-0.1.10-py3-none-any.whl"]


def test_rollback_in_venv(repo):
    old = wheel(repo, "0.1.0")
    wheel(repo, "0.1.1")
    env = repo.parent / "env"
    subprocess.run([sys.executable, "-m", "venv", env], check=True)
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run([python, "-m", "pip", "install", "--no-index", old], check=True)

    def uf(*args):
        return subprocess.check_output([python, "-I", "-m", "ultra_flow.cli", *args], cwd=repo.parent, text=True).strip()

    assert uf("--version") == "uf 0.1.0"
    uf("update")
    assert uf("--version") == "uf 0.1.1"
    uf("update", "--to", "0.1.0")
    assert uf("--version") == "uf 0.1.0"


def test_session_stale_is_detached_and_tools_never_check(repo, monkeypatch):
    (repo / "config.toml").write_text('uf_version = ">=0.1,<0.2"\n')
    path = update.cache_path(repo)
    state.write_json(path, update.read(path, update.settings(repo)) | {"time": time.time() - 86401})
    monkeypatch.setattr(subprocess, "Popen", spawn := Mock())
    monkeypatch.setattr(health, "version", lambda _: None)
    monkeypatch.setattr(health, "_git", lambda *_: "")
    network = Mock(side_effect=AssertionError("network in hook"))
    monkeypatch.setattr(socket, "socket", network)
    monkeypatch.setattr(socket, "getaddrinfo", network)
    payload = {"cwd": str(repo.parent), "session_id": "test", "source": "startup"}
    before = time.monotonic()
    runner.run("claude-code", "SessionStart", json.dumps(payload))
    # Detachment is proven by the mocks (no socket, one Popen); the bound only catches a blocking wait, and hosted
    # Windows runners took 0.66 s for this SessionStart. Hook latency itself is gated by bench/latency.py.
    assert time.monotonic() - before < 2
    spawn.assert_called_once()
    assert "ultra_flow.update" in spawn.call_args.args[0]
    assert spawn.call_args.kwargs.get("start_new_session") or spawn.call_args.kwargs.get("creationflags")
    tool = json.dumps(payload | {"tool_name": "Read", "tool_input": {}})
    for name in ("PreToolUse", "PostToolUse"):
        runner.run("claude-code", name, tool)
    spawn.assert_called_once()
    network.assert_not_called()


def test_automatic_only_next_idle_session(repo, monkeypatch):
    with (repo / "config.toml").open("a") as f:
        f.write('mode = "automatic"\ncheck_interval = "1h"\n')
    wheel(repo, "0.1.2")
    install = Mock()
    monkeypatch.setattr(update, "install", install)
    update.check(repo, worker=True)
    path = update.cache_path(repo)
    data = json.loads(path.read_text())
    assert data["pending"] == "0.1.2"
    update.check(repo)
    journal.append(repo, "demo", "task_start", task="1")
    update.check(repo, session=True)
    install.assert_not_called()
    journal.append(repo, "demo", "task_result", task="1", result="pass")
    assert "Fixes in 0.1.2" in update.check(repo, session=True).context
    install.assert_called_once()
    wheel(repo, "0.1.3")
    monkeypatch.setattr(time, "time", lambda: data["time"] + 3601)
    update.check(repo, worker=True)
    assert "pending" not in json.loads(path.read_text())


@pytest.mark.parametrize("flag", ["CI", "UF_OFFLINE", "UV_OFFLINE", "off"])
def test_disabled(repo, flag, monkeypatch):
    if flag == "off":
        with (repo / "config.toml").open("a") as f:
            f.write("check = false\n")
    else:
        monkeypatch.setenv(flag, "1")
    spawn = Mock()
    monkeypatch.setattr(subprocess, "Popen", spawn)
    update.check(repo)
    spawn.assert_not_called()


def test_timeout_and_preferences(repo, monkeypatch):
    lookup = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(update, "releases", lookup)
    update.check(repo, worker=True)
    update.check(repo, worker=True)
    lookup.assert_called_once()
    assert command(repo, "--skip", "0.1.1") == command(repo, "--snooze", "7d") == 0
    data = json.loads(update.cache_path(repo).read_text())
    assert data["skip"] == "0.1.1" and data["snooze_until"] > time.time() + 6 * update.DAY


def test_sources(monkeypatch):
    name = "ultra_flow-0.1.3-py3-none-any.whl"
    link = f"https://index/files/{name}"
    get = Mock(side_effect=[io.BytesIO(f'<a href="../../files/{name}#sha256=abc">file</a>'.encode()),
                           io.BytesIO(json.dumps({"releases": {"0.1.3": [{"url": link}]}}).encode())])
    monkeypatch.setattr(sources, "urlopen", get)
    assert sources.releases("https://index/simple") == {"0.1.3": link + "#sha256=abc"}
    assert sources.releases("pypi") == {"0.1.3": link}
    assert all(call.kwargs["timeout"] == 1.5 for call in get.call_args_list)
    git = Mock(return_value=Mock(stdout="abcdef\trefs/tags/v1.2.3\n"))
    monkeypatch.setattr(subprocess, "run", git)
    assert sources.releases("git+https://fork/repo@v1") == {"1.2.3": "git+https://fork/repo@v1.2.3"}
    assert git.call_args.kwargs["timeout"] == 1.5


def test_pack_compatibility(repo):
    wheel(repo, "0.1.0")
    local = repo.parent / "pack"
    local.mkdir()
    manifest = local / "pack.toml"
    manifest.write_text('name = "demo"\nversion = "1"\n')
    packs.write_lock(repo, {"demo": packs.install(str(local))})
    for v, spec, expected in [("2", ">=1", "1"), ("3", "~=0.1", "3")]:
        manifest.write_text(f'name = "demo"\nversion = "{v}"\nrequires_uf = "{spec}"\n')
        assert command(repo) == 0
        assert packs.read_lock(repo)["demo"].version == expected


def test_interactive_only(repo, monkeypatch):
    check = Mock()
    monkeypatch.setattr(update, "check", check)
    args = ["-C", str(repo.parent), "config", "list"]
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    assert cli.main(args) == 0
    check.assert_not_called()
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert cli.main(args) == 0
    check.assert_called_once_with(repo.parent)


def test_user_source_overridden_and_cache_fallback(repo, monkeypatch):
    user = update.config.user_file()
    user.parent.mkdir(parents=True)
    user.write_text('uf_version = ">=1"\n[update]\nsource = "pypi"\n')
    monkeypatch.setattr(os, "access", lambda *_: False)
    wheel(repo, "0.1.3")
    update.check(repo, worker=True)
    path = repo / "runs/update-check.json"
    assert json.loads(path.read_text())["latest"] == "0.1.3"
    assert (path.parent / ".gitignore").exists()


def test_staged_wheel_cannot_cross_changed_range(repo, monkeypatch):
    with (repo / "config.toml").open("a") as f:
        f.write('mode = "automatic"\n')
    wheel(repo, "0.1.3")
    update.check(repo, worker=True)
    path = update.cache_path(repo)
    assert json.loads(path.read_text())["pending"] == "0.1.3"
    config = repo / "config.toml"
    config.write_text(config.read_text().replace("<0.2", "<0.1.3"))
    monkeypatch.setattr(update, "install", install := Mock())
    monkeypatch.setattr(subprocess, "Popen", Mock())
    update.check(repo, session=True)
    install.assert_not_called()


def test_mislabeled_wheel_is_refused(repo, monkeypatch):
    wheel(repo, "1.0.0").rename(repo.parent / "dist/ultra_flow-0.1.5-py3-none-any.whl")
    monkeypatch.setattr(update, "install", install := Mock())
    assert command(repo) == 1
    install.assert_not_called()


def test_cache_lock_never_waits_in_hook(repo, monkeypatch):
    monkeypatch.setattr(subprocess, "Popen", spawn := Mock())
    with update.lock(update.cache_path(repo)):
        update.check(repo, session=True)
    spawn.assert_not_called()


def recorded(repo, name):
    from test_hook import event

    file = "S9-SessionStart-startup" if name == "SessionStart" else "S1-UserPromptSubmit-prompt"
    payload = event(f"claude-code-{file}.json", repo.parent) | {"cwd": str(repo.parent)}
    out = runner.run("claude-code", name, json.dumps(payload))
    return (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


@pytest.mark.parametrize("name", ["SessionStart", "UserPromptSubmit"])
@pytest.mark.parametrize("case", ["new", "snoozed", "skipped", "outside", "broken", "automatic", "busy"])
def test_update_prompt(repo, monkeypatch, name, case):
    monkeypatch.setattr(health, "version", lambda _: "2.4")
    monkeypatch.setattr(health, "_git", lambda *_: "")
    if case == "automatic":
        with (repo / "config.toml").open("a") as f:
            f.write('mode = "automatic"\n')
    release = "1.0.0" if case == "outside" else "0.1.2"
    if case != "outside":
        wheel(repo, "0.1.1", "### Added\n- Earlier feature")
    wheel(repo, release, f"## [{release}]\n### Fixed\n- General fix\n- Python imports\n- Claude Code 2.4 hook format\n"
                         "## 0.1.0\n### Added\n- Old feature")
    (repo.parent / "pyproject.toml").touch()
    update.check(repo, worker=True)
    if case == "snoozed":
        assert command(repo, "--snooze", "1h") == 0
    if case == "skipped":
        assert command(repo, "--skip", release) == 0
    if case == "busy":
        journal.append(repo, "demo", "task_start", task="one")
    if case == "broken":
        runner.run("claude-code", "PreToolUse", json.dumps({"cwd": str(repo.parent), "tool_name": "Write"}))
    monkeypatch.setattr(update, "install", Mock())
    monkeypatch.setattr(update, "releases", Mock(side_effect=AssertionError("network in hook")))
    text = recorded(repo, name)
    if case == "automatic" and name == "SessionStart":
        from ultra_flow import project
        from ultra_flow.next import render

        assert "uf 0.1.0 -> 0.1.2" in render(project.find(repo))
    if case in ("snoozed", "skipped", "automatic", "busy"):
        assert "Update uf" not in text and "--snooze" not in text
        return
    assert "0.1.0" in text and release in text and str(repo.parent / "dist") in text
    assert "Old feature" not in text
    if case == "outside":
        assert "groom" in text and "uf_version" in text and "uf update" not in text
        return
    assert "Added" in text and "Earlier feature" in text and "Fixed" in text
    assert text.index("Claude Code") < text.index("Python imports") < text.index("General fix")
    assert "uf update --snooze" in text and "uf update --skip 0.1.2" in text
    assert "`uf update`" in text and text.endswith("`uf update --to 0.1.0`.")
    if case == "broken":
        assert "uf 0.1.2 fixes" in text and "ULTRA_FLOW=off" in text


def test_prompt_only_at_task_boundaries(repo):
    wheel(repo, "0.1.1")
    update.check(repo, worker=True)
    name = "UserPromptSubmit"
    assert "Update uf" in recorded(repo, name)
    assert "Update uf" not in recorded(repo, name)
    journal.append(repo, "demo", "task_start", task="one")
    assert "Update uf" not in recorded(repo, name)
    journal.append(repo, "demo", "task_result", task="one", result="pass")
    assert "Update uf" in recorded(repo, name)
    assert "Update uf" not in recorded(repo, name)


def test_mismatch_blocks_approved_writes_even_with_a_warm_snapshot(tmp, monkeypatch):
    from test_hook import approve, event, reason, run

    approve(tmp)
    payload = event("claude-code-S1-PreToolUse-Write.json", tmp)
    payload["tool_input"]["file_path"] = str(tmp / "proj/src/allowed.txt")
    assert run("claude-code", "PreToolUse", payload) is None
    malformed = payload | {"tool_input": None}
    assert "hook format" in reason(run("claude-code", "PreToolUse", malformed))
    assert "ULTRA_FLOW=off" in reason(run("claude-code", "PreToolUse", payload))
    plan = payload | {"tool_input": payload["tool_input"] | {"file_path": str(tmp / "proj/openspec/changes/demo/proposal.md")}}
    assert run("claude-code", "PreToolUse", plan) is None or "hook format" not in reason(run("claude-code", "PreToolUse", plan))
    monkeypatch.setenv("ULTRA_FLOW", "off")
    assert run("claude-code", "PreToolUse", payload) is None
    assert run("claude-code", "PreToolUse", malformed) is None
