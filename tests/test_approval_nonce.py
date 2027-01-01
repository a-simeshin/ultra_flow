"""A detected framework with question skills makes a plain "yes" ambiguous: approval needs the nonce or the change name."""

import pytest
from test_hook import event, run

from ultra_flow import approval

NAME = "demo-k3f9"
ASKER = '''schema_version = 1
id = "asker"
name = "Asker"
version_range = ">=1,<2"
write_mcp_tools = []
question_skills = ["grilling"]

[detect]
dirs = ["docs/asker"]
'''


def typed(tmp, text):
    out = run("claude-code", "UserPromptSubmit", event("claude-code-S1-UserPromptSubmit-prompt.json", tmp) | {"prompt": text})
    return (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


@pytest.fixture
def pending(tmp):
    return approval.request(tmp / "proj/.ultra_flow", NAME)["nonce"]


@pytest.fixture
def asker(tmp):
    (tmp / "proj/.ultra_flow/coexist").mkdir()
    (tmp / "proj/.ultra_flow/coexist/asker.toml").write_text(ASKER)
    (tmp / "proj/docs/asker").mkdir(parents=True)
    return tmp


def status(tmp):
    return approval.read(tmp / "proj/.ultra_flow", NAME)["status"]


def test_with_a_question_framework_yes_stays_pending_and_the_nonce_approves(asker, pending):
    context = typed(asker, "yes")
    assert status(asker) == "pending" and f"approve {pending}" in context
    assert f"APPROVED {NAME}" in typed(asker, f"approve {pending}")
    assert status(asker) == "approved"


def test_with_a_question_framework_the_change_name_approves(asker, pending):
    typed(asker, f"ok {NAME}")
    assert status(asker) == "approved"


def test_in_bare_uf_yes_approves(tmp, pending):
    assert f"APPROVED {NAME}" in typed(tmp, "yes")
    assert status(tmp) == "approved"


def test_an_empty_prompt_is_ignored(tmp, pending):
    assert typed(tmp, "") == "" and typed(tmp, "   ") == ""
    assert status(tmp) == "pending"
