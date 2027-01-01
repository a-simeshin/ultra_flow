import json
import subprocess

import pytest
from test_hook import event, run

from ultra_flow import approval, project
from ultra_flow.gates.review import plan_hash
from ultra_flow.hooks import session

NAME = "demo-k3f9"
PROMPT = "claude-code-S1-UserPromptSubmit-prompt.json"


def uf(tmp, *args):
    return subprocess.run(["uf", "-C", str(tmp / "proj"), *args], capture_output=True, text=True, check=False)


def typed(tmp, text):
    out = run("claude-code", "UserPromptSubmit", event(PROMPT, tmp) | {"prompt": text})
    return (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


def review(tmp, verdict="PASS", h=None):
    h = h or plan_hash(project.find(tmp / "proj"), NAME)
    (tmp / f"proj/.ultra_flow/changes/{NAME}/review.md").write_text(f"## m (cycle 1)\n\nVerdict: {verdict}\nPlan hash: {h}\n\nNo findings.\n")
    approval.request(tmp / "proj/.ultra_flow", NAME)  # the review precedes the request it is bound into


@pytest.fixture
def pending(tmp):
    approval.request(tmp / "proj/.ultra_flow", NAME)
    return tmp


def test_without_auto_mode_approve_auto_exits_1(pending):
    review(pending)
    r = uf(pending, "approve", "--auto", NAME)
    assert r.returncode == 1 and "autonomous mode is off" in r.stderr
    assert approval.read(pending / "proj/.ultra_flow", NAME)["status"] == "pending"


@pytest.mark.parametrize("command", ["/ultra_flow:auto demo-k3f9", "/ultra_flow:auto"])
def test_auto_mode_and_a_pass_review_record_an_automatic_approval(pending, command):
    assert "autonomous mode is on" in typed(pending, command)
    review(pending)
    r = uf(pending, "approve", "--auto", NAME)
    assert r.returncode == 0, r.stderr
    record = approval.read(pending / "proj/.ultra_flow", NAME)
    assert record["status"] == "approved" and record["by"] == "auto" and record["message"] == command


@pytest.mark.parametrize(("verdict", "stale"), [("FAIL", False), ("PASS", True)])
def test_a_failed_or_stale_review_exits_1(pending, verdict, stale):
    typed(pending, f"/ultra_flow:auto {NAME}")
    review(pending, verdict, "0" * 64 if stale else None)
    r = uf(pending, "approve", "--auto", NAME)
    assert r.returncode == 1 and ("not PASS" in r.stderr or "another plan" in r.stderr)


def test_auto_off_disables_it(pending):
    typed(pending, f"/ultra_flow:auto {NAME}")
    typed(pending, "/ultra_flow:auto")
    assert "autonomous mode is off" in typed(pending, "/ultra_flow:auto off")
    review(pending)
    assert uf(pending, "approve", "--auto", NAME).returncode == 1


def test_the_model_cannot_enable_auto_mode_through_tool_input(pending):
    e = event("claude-code-S1-PreToolUse-Write.json", pending)
    e["tool_input"] = {"file_path": e["tool_input"]["file_path"], "content": f"/ultra_flow:auto {NAME}"}
    run("claude-code", "PreToolUse", e)
    bash = e | {"tool_name": "Bash", "tool_input": {"command": f"echo /ultra_flow:auto {NAME}"}}
    run("claude-code", "PreToolUse", bash)
    assert not (pending / f"proj/.ultra_flow/changes/{NAME}/auto.json").exists()
    assert not session.read(e["session_id"]).get("auto")
    review(pending)
    assert uf(pending, "approve", "--auto", NAME).returncode == 1


def test_the_agent_cannot_write_auto_json(pending):
    e = event("claude-code-S1-PreToolUse-Write.json", pending)
    e["tool_input"]["file_path"] = str(pending / f"proj/.ultra_flow/changes/{NAME}/auto.json")
    out = run("claude-code", "PreToolUse", e)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_the_auto_command_is_not_taken_as_remarks(pending):
    assert "not an approval" not in typed(pending, f"/ultra_flow:auto {NAME}")
    assert json.loads((pending / f"proj/.ultra_flow/changes/{NAME}/auto.json").read_text())["by_message"] == f"/ultra_flow:auto {NAME}"
