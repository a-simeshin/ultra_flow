import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from ultra_flow import hook

EVENTS = ROOT / "tests/fixtures/events"
FIXTURE = ROOT / "tests/fixtures/projects/minimal"
CHANGE = ".ultra_flow/changes/demo-k3f9"


@pytest.fixture
def tmp(tmp_path):
    shutil.copytree(FIXTURE, tmp_path / "proj")
    (tmp_path / "home").mkdir()
    return tmp_path


def approve(tmp):
    change = tmp / "proj" / CHANGE
    (change / "approval.json").write_text(json.dumps({"hash": hook.contract_hash(change / "contract.json")}))


def event(name, tmp):
    return json.loads((EVENTS / name).read_text().replace("@TMP@", str(tmp)))


def run(dialect, name, payload):
    r = subprocess.run([sys.executable, str(ROOT / "src/ultra_flow/hook.py"), dialect, name], input=json.dumps(payload), capture_output=True, text=True, check=True)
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
    contract.write_text(json.dumps({"files": ["src/allowed.txt", "src/forbidden.txt"]}))
    out = run("claude-code", "PreToolUse", event("claude-code-S1-PreToolUse-Write.json", tmp))
    assert "not approved" in reason(out), "editing the contract after approval must void the approval"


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
    assert "hook failed" in reason(out), "a crashing gate must deny, not pass"


def test_phrase_with_nonce_approves(tmp):
    change = tmp / "proj" / CHANGE
    (change / "pending.json").write_text(json.dumps({"nonce": "K7P2"}))
    e = event("gigacode-S1-UserPromptSubmit-prompt.json", tmp)
    e["prompt"] = "approve K7P2"
    run("gigacode", "UserPromptSubmit", e)
    assert json.loads((change / "approval.json").read_text())["by"] == "phrase", "the typed phrase with the nonce must record approval"


@pytest.mark.parametrize("prompt", ["approve", "approve WRONG", "please approve K7P2 now"])
def test_phrase_without_exact_nonce_does_not_approve(tmp, prompt):
    change = tmp / "proj" / CHANGE
    (change / "pending.json").write_text(json.dumps({"nonce": "K7P2"}))
    e = event("claude-code-S1-UserPromptSubmit-prompt.json", tmp)
    e["prompt"] = prompt
    run("claude-code", "UserPromptSubmit", e)
    assert not (change / "approval.json").exists(), "only the exact phrase with the nonce approves"


def test_gigacode_empty_continuation_prompt_is_ignored(tmp):
    change = tmp / "proj" / CHANGE
    (change / "pending.json").write_text(json.dumps({"nonce": "K7P2"}))
    run("gigacode", "UserPromptSubmit", event("gigacode-S1-UserPromptSubmit-empty.json", tmp))
    assert (change / "pending.json").exists(), "GigaCode fires UserPromptSubmit with an empty prompt after a tool result"
