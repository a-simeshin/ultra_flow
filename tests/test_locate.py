import json
import subprocess

from test_hook import run

from ultra_flow import config
from ultra_flow.hooks import session


def uf(*args):
    return subprocess.check_output(["uf", *args], text=True)


def test_locate(tmp, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "home"))
    alpha, beta = tmp / "team/group/alpha", tmp / "beta"
    for repo in (alpha, beta, tmp / "team/group/deeper/alpha"):
        subprocess.run(["git", "init", "-q", repo], check=True)
    (alpha / ".ultra_flow").mkdir()
    subprocess.run(["git", "-C", beta, "remote", "add", "origin", "https://example.org/widget.git"], check=True)
    assert uf("-C", tmp, "locate", "a") == ""
    cfg = config.user_file()
    cfg.parent.mkdir()
    cfg.write_text(f"locate.roots = [{json.dumps(str(tmp))}]\n")
    one = uf("-C", tmp, "locate", "alpha").splitlines()
    assert len(one) == 1 and str(alpha) in one[0] and "uf" in one[0]
    assert set(uf("-C", tmp, "locate", "a").splitlines()) == {*one, str(beta)}
    assert uf("-C", tmp, "locate", "widget").strip() == str(beta)


def test_use(tmp):
    repo = tmp / "proj"
    (repo / "AGENTS.md").write_text("Project rules")
    (repo / "CLAUDE.md").write_text("Fallback rules")
    out = uf("use", repo / "src", "--session", "sample")
    assert session.read("sample")["project"] == str(repo.resolve())
    assert "Project rules" in out and "Fallback rules" not in out
    assert "demo-k3f9 (grooming)" in out and "session sample" in out
    assert f"working in `{repo.resolve()}`" in out
    assert uf("use", tmp / "home", "--session", "sample") == ""


def test_cwd_changed(tmp):
    first, second = tmp / "proj", tmp / "second"
    (second / ".ultra_flow").mkdir(parents=True)
    (second / "CLAUDE.md").write_text("Second rules" + "x" * 8192 + "excluded")
    uf("use", first, "--session", "sample")
    session.remember("sample", auto=True, by_message="/ultra_flow:auto")
    payload = {"session_id": "sample", "cwd": str(first), "old_cwd": str(first), "new_cwd": str(second)}
    assert run("claude-code", "CwdChanged", payload) is None  # CwdChanged output never reaches the model
    prompt = {"session_id": "sample", "cwd": str(second), "prompt": "go on", "hook_event_name": "UserPromptSubmit"}
    out = run("claude-code", "UserPromptSubmit", prompt)["hookSpecificOutput"]["additionalContext"]
    assert "Second rules" in out and "excluded" not in out and "truncated" in out
    assert f"working in `{second.resolve()}`" in out
    assert session.read("sample")["project"] == str(second.resolve())
    assert not session.read("sample")["auto"]
    assert "Second rules" not in (run("claude-code", "UserPromptSubmit", prompt) or {}).get("hookSpecificOutput", {}).get("additionalContext", "")
    assert run("claude-code", "CwdChanged", payload | {"old_cwd": str(second)}) is None
    assert run("claude-code", "CwdChanged", payload | {"new_cwd": str(tmp / "home")}) is None
    run("claude-code", "UserPromptSubmit", {"session_id": "sample", "cwd": str(first), "prompt": "go"})
    assert f"working in `{second.resolve()}`" in uf("-C", first, "next", "--session", "sample")
    write = payload | {"cwd": str(second), "tool_name": "Write", "tool_input": {"file_path": str(first / "src/allowed.txt")}}
    assert run("claude-code", "PreToolUse", write)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_failed_use_preserves_active_project(tmp):
    uf("use", tmp / "proj", "--session", "sample")
    before = session.read("sample")
    broken = tmp / "broken"
    (broken / ".ultra_flow").mkdir(parents=True)
    (broken / ".ultra_flow/config.toml").write_text("invalid =")
    result = subprocess.run(["uf", "use", broken, "--session", "sample"], check=False, capture_output=True, text=True)
    assert result.returncode == 1 and "config.toml" in result.stderr
    assert session.read("sample") == before
