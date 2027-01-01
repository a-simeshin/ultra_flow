"""A lifecycle skill of a detected framework is denied at entry with the uf step that replaces it; techniques pass."""

from test_hook import event, run

SKILL = "claude-code-S12-PreToolUse-Skill.json"
EXPANSION = "claude-code-S12-UserPromptExpansion-route.json"
REASON = "superpowers:writing-plans is replaced here"


def skill(tmp, name="superpowers:writing-plans", **extra):
    payload = event(SKILL, tmp)
    payload["tool_input"] = {"skill": name, **extra}
    return run("claude-code", "PreToolUse", payload)


def detected(tmp, folder="docs/superpowers"):
    (tmp / "proj" / folder).mkdir(parents=True)
    return tmp


def test_lifecycle_skill_is_denied_with_the_routing_target(tmp):
    spec = skill(detected(tmp))["hookSpecificOutput"]
    assert spec["permissionDecision"] == "deny"
    assert REASON in spec["permissionDecisionReason"] and "ultra_flow:uf groom" in spec["permissionDecisionReason"]


def test_slash_command_is_blocked_before_it_expands(tmp):
    out = run("claude-code", "UserPromptExpansion", event(EXPANSION, detected(tmp)))
    assert out["decision"] == "block" and REASON in out["reason"]


def test_technique_skill_and_undetected_framework_pass(tmp):
    assert skill(tmp) is None, "superpowers is not detected in this project"
    assert skill(detected(tmp), "superpowers:systematic-debugging") is None
    assert skill(tmp, "other-plugin:writing-plans") is None, "a same-named skill of another plugin passes"


def test_subagent_reports_the_denial_to_the_orchestrator(tmp):
    payload = event(SKILL, detected(tmp)) | {"agent_id": "a1"}
    reason = run("claude-code", "PreToolUse", payload)["hookSpecificOutput"]["permissionDecisionReason"]
    assert reason.startswith("stop and report this denial to the orchestrator: ") and REASON in reason


def test_openspec_rule_applies_only_to_uf_changes(tmp):
    detected(tmp, "openspec")
    assert skill(tmp, "openspec-apply-change", args="demo-k3f9")["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert skill(tmp, "openspec-apply-change", args="their-own-change") is None


def test_gsd_routes_both_its_installer_command_and_its_plugin_skill(tmp):
    from ultra_flow import coexist

    root = detected(tmp, ".planning") / "proj"
    for name in ("gsd:quick", "gsd-core:gsd-quick", "gsd-quick"):
        assert "Define the quick task as a uf change" in (coexist.route(root, name) or ""), name
    assert coexist.route(root, "other:quick") is None, "a same-named skill of another plugin passes"
