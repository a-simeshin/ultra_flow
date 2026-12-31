import json
import os
import subprocess
import sys

import pytest
from test_hook import approve, event

from ultra_flow import project, state
from ultra_flow.modules import builtins

WRITE = "claude-code-S1-PreToolUse-Write.json"


def test_crlf_and_lf_copies_hash_the_same(tmp_path):
    lf, crlf, cr = tmp_path / "lf/contract.json", tmp_path / "crlf/contract.json", tmp_path / "cr/contract.json"
    for path, end in ((lf, "\n"), (crlf, "\r\n"), (cr, "\r")):
        path.parent.mkdir()
        path.write_bytes(end.join(['{', ' "name": "demo"', '}', '']).encode())
    assert state.content_hash([lf]) == state.content_hash([crlf]) == state.content_hash([cr])


@pytest.mark.parametrize("platform, same", [("darwin", True), ("win32", True), ("linux", False)])
def test_paths_compare_case_insensitively_on_windows_and_macos(monkeypatch, platform, same):
    monkeypatch.setattr(sys, "platform", platform)
    assert project.same_path("SRC/A.txt", "src/a.txt") is same
    req = {"changes": [{"name": "c", "approved": True, "reason": "", "files": ["src/a.txt"]}], "paths": ["SRC/A.txt"]}
    assert (builtins.scope(req)["verdict"] == "pass") is same


@pytest.mark.parametrize("platform", ["darwin", "win32"])
def test_protected_state_is_case_insensitive_there(monkeypatch, platform):
    monkeypatch.setattr(sys, "platform", platform)
    req = {"changes": [], "paths": [".ULTRA_FLOW/Config.toml"]}
    assert builtins.protected_state(req)["verdict"] == "fail"


def test_cyrillic_deny_reason_survives_a_cp1251_console(tmp):
    approve(tmp)
    payload = event(WRITE, tmp)
    payload["tool_input"]["file_path"] = str(tmp / "proj/src/файл.txt")
    r = subprocess.run(["uf", "hook", "claude-code", "PreToolUse"], input=json.dumps(payload).encode(), capture_output=True,
                       env={**os.environ, "PYTHONIOENCODING": "cp1251"}, check=True)
    reason = json.loads(r.stdout.decode("utf-8"))["hookSpecificOutput"]["permissionDecisionReason"]
    assert "файл.txt" in reason


def test_uf_prints_utf8_on_a_latin1_console(tmp):
    (tmp / "proj/.ultra_flow/config.toml").write_text('[language]\nnote = "привет"\n', encoding="utf-8")
    r = subprocess.run(["uf", "-C", str(tmp / "proj"), "config", "get", "language.note"], capture_output=True,
                       env={**os.environ, "PYTHONIOENCODING": "latin-1"}, check=False)
    assert r.returncode == 0 and r.stdout.decode("utf-8").startswith("привет")


def test_gitattributes_fragment(tmp_path):
    assert project.gitattributes_fragment(tmp_path) == ".ultra_flow/** text eol=lf"
    (tmp_path / ".gitattributes").write_text("* text=auto\n.ultra_flow/** text eol=lf\n")
    assert project.gitattributes_fragment(tmp_path) is None
