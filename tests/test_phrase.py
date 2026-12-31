import pytest
from test_hook import event, run

from ultra_flow import approval
from ultra_flow.modules.builtins import approval_phrase

NAME = "demo-k3f9"
PENDING = [{"name": "add-auth", "nonce": "7f3a"}]


@pytest.mark.parametrize(("text", "approves"), [
    ("lgtm", True), ("Approve 7f3a", True), ("ok add-auth", True), ("Yes, looks good.", True),
    ("I agree, but remove X", False), ("yes?", False), ("", False), ("approve 0000", False),
    ("please approve 7f3a now", False), ("yes yes yes yes yes yes yes", False),
])
def test_phrase_table(text, approves):
    out = approval_phrase({"text": text, "pending": PENDING, "require_nonce": False})
    assert (out.get("approve") == "add-auth") is approves


def test_several_pending_changes_need_the_name_or_nonce():
    pending = [*PENDING, {"name": "export-rows", "nonce": "b2c4"}]
    assert "approve" not in approval_phrase({"text": "yes", "pending": pending})
    assert approval_phrase({"text": "yes b2c4", "pending": pending})["approve"] == "export-rows"


def prompt(tmp, text, config=""):
    state = tmp / "proj/.ultra_flow"
    if config:
        (state / "config.toml").write_text(config)
    nonce = approval.request(state, NAME)["nonce"]
    out = run("claude-code", "UserPromptSubmit", event("claude-code-S1-UserPromptSubmit-prompt.json", tmp) | {"prompt": text.format(nonce=nonce)})
    return approval.read(state, NAME), (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


def test_a_plain_phrase_approves_the_only_pending_change(tmp):
    record, context = prompt(tmp, "lgtm")
    assert record["status"] == "approved" and record["by"] == "phrase" and record["message"] == "lgtm"
    assert f"APPROVED {NAME}" in context


def test_remarks_are_feedback(tmp):
    record, context = prompt(tmp, "I agree, but remove X")
    assert record["status"] == "pending" and "not an approval" in context


def test_require_nonce_refuses_a_plain_yes_and_takes_the_nonce(tmp):
    assert prompt(tmp, "yes", "[approval]\nrequire_nonce = true\n")[0]["status"] == "pending"
    assert prompt(tmp, "approve {nonce}")[0]["status"] == "approved"


def test_the_approve_command_expansion_records_by_command(tmp):
    state = tmp / "proj/.ultra_flow"
    approval.request(state, NAME)
    out = run("claude-code", "UserPromptExpansion", event("claude-code-S7-UserPromptExpansion-approve.json", tmp))
    assert approval.read(state, NAME)["by"] == "command"
    assert out["hookSpecificOutput"] == {"hookEventName": "UserPromptExpansion", "additionalContext": f"APPROVED {NAME}: the human approved the change; building may start."}


def test_disabling_the_module_stops_approval_by_phrase(tmp):
    assert prompt(tmp, "lgtm", '[modules.approval-phrase]\nmode = "off"\n')[0]["status"] == "pending"
