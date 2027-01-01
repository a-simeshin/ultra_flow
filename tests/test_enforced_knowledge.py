"""An enforce: true corporate page beats user pages; a project page wins only through an approved exception."""

import json

import test_approval
from test_hook import approve, event, run

from ultra_flow import context

TOPIC = "security/secrets"


def page(source, body, enforce=False):
    return {"source": source, "topic": TOPIC, "path": f"{source}.md", "version": "1", "tags": ["security"],
            "body": body, "stale": False, "enforce": enforce}


CORPORATE = page("obsidian", "Secrets come from the vault.", enforce=True)


def test_a_user_page_cannot_override_an_enforced_page():
    result = context.report([page("user", "Env files are fine."), CORPORATE], {"security"}, None)
    assert [i["source"] for i in result["items"]] == ["obsidian"]
    assert result["overrides"] == [f"obsidian (enforced) overrides user on {TOPIC}"]


def test_a_project_page_overrides_only_through_an_approved_exception():
    items = [page("project", "This service reads a mounted file."), CORPORATE]
    assert [i["source"] for i in context.report(items, {"security"}, None)["items"]] == ["obsidian"]
    waived = context.report(items, {"security"}, None, frozenset({TOPIC}))
    assert [i["source"] for i in waived["items"]] == ["project"]
    assert waived["overrides"] == [f"project overrides obsidian on {TOPIC}"]


def test_a_user_page_cannot_claim_enforce():
    result = context.report([page("user", "Mine.", enforce=True), page("project", "Ours.")], {"security"}, None)
    assert [i["source"] for i in result["items"]] == ["project"]


def edit(contract, **fields):
    contract.write_text(json.dumps(json.loads(contract.read_text()) | fields))


def test_an_exception_added_after_approval_denies_writes(tmp):
    contract = tmp / "proj/.ultra_flow/changes/demo-k3f9/contract.json"
    edit(contract, plan_hash="0" * 64)  # as an OpenSpec contract: the plan hash alone does not cover contract.json
    approve(tmp)
    write = event("claude-code-S1-PreToolUse-Write.json", tmp)
    write["tool_input"]["file_path"] = str(tmp / "proj/src/allowed.txt")
    assert run("claude-code", "PreToolUse", write) is None
    edit(contract, knowledge_exceptions=[TOPIC])
    out = run("claude-code", "PreToolUse", write)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"


repo = test_approval.repo  # an OpenSpec change demo with its contract


def test_the_proposal_line_becomes_the_contract_field(repo):
    proposal = repo / test_approval.CHANGE / "proposal.md"
    proposal.write_text(proposal.read_text(encoding="utf-8") + f"\n**Knowledge exceptions:** `{TOPIC}`, api/errors\n", encoding="utf-8")
    assert test_approval.uf(repo, "contract", "demo").returncode == 0
    contract = json.loads((repo / ".ultra_flow/changes/demo/contract.json").read_text())
    assert contract["knowledge_exceptions"] == ["api/errors", TOPIC]
