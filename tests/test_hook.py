import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
from ultra_flow import approval

EVENTS = ROOT / "tests/dialects"
CHANGE = ".ultra_flow/changes/demo-k3f9"


def approve(tmp):
    approval.request(tmp / "proj/.ultra_flow", "demo-k3f9")
    approval.record(tmp / "proj/.ultra_flow", "demo-k3f9", "command", "test")


def event(name, tmp):
    return json.loads((EVENTS / name.replace("-S", "/S", 1)).read_text().replace("@TMP@", json.dumps(str(tmp))[1:-1]))


def run(dialect, name, payload):
    r = subprocess.run(["uf", "hook", dialect, name], input=json.dumps(payload), capture_output=True, text=True, check=True)
    return json.loads(r.stdout) if r.stdout.strip() else None


def reason(out):
    return out["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.parametrize("name", ["claude-code-S1-PreToolUse-Write.json", "gigacode-S1-PreToolUse-write_file.json", "claude-code-S5-PreToolUse-Write.json", "gigacode-S5-PreToolUse-write_file.json"])
def test_write_outside_files_is_denied(tmp, name):
    approve(tmp)
    out = run(name.split("-S")[0], "PreToolUse", event(name, tmp))
    assert "outside Files" in reason(out), "a recorded write outside Files must be denied"


@pytest.mark.parametrize("name", ["claude-code-S1-PreToolUse-Write.json", "gigacode-S1-PreToolUse-write_file.json"])
def test_write_before_approval_is_denied(tmp, name):
    out = run(name.split("-S")[0], "PreToolUse", event(name, tmp))
    assert "not approved" in reason(out), "a write before approval must be denied"


def test_changed_contract_voids_approval(tmp):
    approve(tmp)
    contract = tmp / "proj" / CHANGE / "contract.json"
    c = json.loads(contract.read_text())
    c["tasks"][0]["files"].append("src/forbidden.txt")
    contract.write_text(json.dumps(c))
    out = run("claude-code", "PreToolUse", event("claude-code-S1-PreToolUse-Write.json", tmp))
    assert "edited after approval" in reason(out), "editing the contract after approval must void the approval"


def test_write_inside_files_passes_silently(tmp):
    approve(tmp)
    e = event("claude-code-S1-PreToolUse-Write.json", tmp)
    e["tool_input"]["file_path"] = str(tmp / "proj/src/allowed.txt")
    assert run("claude-code", "PreToolUse", e) is None, "uf never returns allow, it stays silent"


def test_read_tool_is_ignored(tmp):
    assert run("gigacode", "PreToolUse", event("gigacode-S5-PreToolUse-read_file.json", tmp)) is None, "read tools are not gated"


def test_write_outside_any_project_is_ignored(tmp):
    e = event("claude-code-S5-PreToolUse-Write.json", tmp)
    e["tool_input"]["file_path"] = str(tmp / "home/notes.txt")
    assert run("claude-code", "PreToolUse", e) is None, "uf is silent outside uf projects"


def test_broken_state_fails_closed(tmp):
    (tmp / "proj" / CHANGE / "approval.json").write_text("{broken")
    out = run("claude-code", "PreToolUse", event("claude-code-S1-PreToolUse-Write.json", tmp))
    assert "internal error" in reason(out), "a crashing gate must deny, not pass"


def test_phrase_with_nonce_approves(tmp):
    change = tmp / "proj" / CHANGE
    nonce = approval.request(tmp / "proj/.ultra_flow", "demo-k3f9")["nonce"]
    e = event("gigacode-S1-UserPromptSubmit-prompt.json", tmp)
    e["prompt"] = f"approve {nonce}"
    run("gigacode", "UserPromptSubmit", e)
    assert approval.read(change.parent.parent, "demo-k3f9")["by"] == "phrase", "the typed phrase with the nonce must record approval"


@pytest.mark.parametrize("prompt", ["approve WRONG", "please approve {nonce} now"])
def test_phrase_without_exact_nonce_does_not_approve(tmp, prompt):
    change = tmp / "proj" / CHANGE
    nonce = approval.request(tmp / "proj/.ultra_flow", "demo-k3f9")["nonce"]
    e = event("claude-code-S1-UserPromptSubmit-prompt.json", tmp)
    e["prompt"] = prompt.format(nonce=nonce)
    run("claude-code", "UserPromptSubmit", e)
    assert approval.read(change.parent.parent, "demo-k3f9")["status"] == "pending", "only the exact phrase with the nonce approves"


def test_gigacode_empty_continuation_prompt_is_ignored(tmp):
    change = tmp / "proj" / CHANGE
    approval.request(tmp / "proj/.ultra_flow", "demo-k3f9")
    run("gigacode", "UserPromptSubmit", event("gigacode-S1-UserPromptSubmit-empty.json", tmp))
    assert approval.read(change.parent.parent, "demo-k3f9")["status"] == "pending", "GigaCode fires UserPromptSubmit with an empty prompt after a tool result"


def test_notebook_edit_outside_files_is_denied(tmp):
    approve(tmp)
    out = run("claude-code", "PreToolUse", event("claude-code-S1-PreToolUse-NotebookEdit.json", tmp))
    assert "outside Files" in reason(out), "a NotebookEdit outside Files must be denied"


def test_declared_mcp_edit_tool_is_gated_and_undeclared_passes(tmp):
    approve(tmp)
    (tmp / "proj/.ultra_flow/coexist").mkdir()
    (tmp / "proj/.ultra_flow/coexist/example.toml").write_text(
        (ROOT / "tests/fixtures/coexist/example/.ultra_flow/coexist/example.toml").read_text())
    e = event("claude-code-S1-PreToolUse-mcp__example__write_note.json", tmp)
    assert "outside Files" in reason(run("claude-code", "PreToolUse", e)), "a declared MCP edit tool outside Files must be denied"
    e["tool_name"] = "mcp__example__read_note"
    assert run("claude-code", "PreToolUse", e) is None, "an undeclared MCP tool is outside the guarantees"


@pytest.fixture
def pinned(tmp):
    (tmp / "proj/.ultra_flow/config.toml").write_text('uf_version = ">=99,<100"\n')
    return tmp


def test_uf_outside_the_pinned_range_denies_writes_with_the_install_command(pinned):
    from ultra_flow.hooks import runner

    out = runner.run("claude-code", "PreToolUse", json.dumps(event("claude-code-S1-PreToolUse-Write.json", pinned)))
    reason = out["hookSpecificOutput"]["permissionDecisionReason"]
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert 'uv tool install "ultra-flow>=99,<100"' in reason and "**Next**" in reason


def test_uf_outside_the_pinned_range_tells_other_events(pinned):
    from ultra_flow.hooks import runner

    e = event("claude-code-S1-PreToolUse-Write.json", pinned)
    prompt = {k: e[k] for k in ("session_id", "cwd")} | {"hook_event_name": "UserPromptSubmit", "prompt": "hi"}
    out = runner.run("claude-code", "UserPromptSubmit", json.dumps(prompt))
    assert 'uv tool install "ultra-flow>=99,<100"' in out["hookSpecificOutput"]["additionalContext"]
    read = e | {"tool_name": "Read", "tool_input": {"file_path": e["tool_input"]["file_path"]}}
    assert "ultra-flow>=99" not in json.dumps(runner.run("claude-code", "PreToolUse", json.dumps(read)))
