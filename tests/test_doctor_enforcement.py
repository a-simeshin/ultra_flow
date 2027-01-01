import json
import os
from pathlib import Path

import pytest
from conftest import fake_tool

from ultra_flow import render
from ultra_flow.principles import enforcement


def install(home: Path, command: str | None = None) -> None:
    """The gigacode adapter's settings.json, optionally with the PreToolUse hook replaced."""
    settings = json.loads(render.render_all()["gigacode"]["settings.json"])
    if command:
        settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = command
    (home / "settings.json").write_text(json.dumps(settings))


@pytest.fixture
def home(tmp_path, monkeypatch):
    home = tmp_path / "gigacode-home"
    home.mkdir()
    monkeypatch.setenv("GIGACODE_HOME", str(home))
    return home


def test_gate_on_passes(tmp, home):
    install(home)
    row = enforcement.check(tmp / "proj")
    assert row["status"] == "ok" and "gigacode" in row["detail"]


def test_pass_through_hook_fails(tmp, home, monkeypatch):
    fake_tool(tmp / "bin/passthrough", "sys.stdin.read()")
    monkeypatch.setenv("PATH", str(tmp / "bin") + os.pathsep + os.environ["PATH"])
    install(home, "passthrough hook gigacode PreToolUse")
    row = enforcement.check(tmp / "proj")
    assert row["status"] == "fail" and row["detail"] == "gates are not enforcing on gigacode"
    assert "uf install gigacode" in row["fix"]


def test_probe_never_creates_files(tmp, home):
    install(home)
    enforcement.check(tmp / "proj")
    assert not (tmp / "proj" / enforcement.PROBES[0]).parent.exists()


def test_nothing_installed_warns(tmp, home):
    assert enforcement.check(tmp / "proj")["status"] == "warn"
