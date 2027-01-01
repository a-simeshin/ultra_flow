import json

import pytest
from test_hook import CHANGE, approve, event, reason, run

from ultra_flow import config, modules, state


def write(tmp, rel, agent_id=None):
    e = event("claude-code-S1-PreToolUse-Write.json", tmp)
    e["tool_input"]["file_path"] = str(tmp / "proj" / rel)
    if agent_id:
        e["agent_id"] = agent_id
    return run("claude-code", "PreToolUse", e)


def test_scope_denies_outside_files(tmp):
    approve(tmp)
    assert "outside Files" in reason(write(tmp, "src/forbidden.txt"))
    assert write(tmp, "src/allowed.txt") is None


def test_approval_denies_before_approval_and_names_the_next_step(tmp):
    r = reason(write(tmp, "src/allowed.txt"))
    assert "not approved" in r and "uf approve --request demo-k3f9" in r


def test_plan_files_are_writable_before_approval(tmp):
    assert write(tmp, "openspec/changes/x/tasks.md") is None


@pytest.mark.parametrize("rel", [f"{CHANGE}/approval.json", ".ultra_flow/config.toml", f"{CHANGE}/journal.jsonl"])
def test_protected_state_denies_even_when_listed_in_files(tmp, rel):
    contract = tmp / "proj" / CHANGE / "contract.json"
    c = json.loads(contract.read_text())
    c["tasks"][0]["files"].append(rel)
    contract.write_text(json.dumps(c))
    approve(tmp)
    assert "uf state" in reason(write(tmp, rel))


def test_other_uf_state_is_writable_only_through_files(tmp):
    approve(tmp)
    assert "uf state" in reason(write(tmp, ".ultra_flow/notes.md"))


def test_protected_state_cannot_be_weakened(tmp):
    (tmp / "proj/.ultra_flow/config.toml").write_text('[modules.protected-state]\nmode = "off"\n')
    with pytest.raises(config.ConfigError, match="always blocks"):
        config.load(tmp / "proj/.ultra_flow")
    assert "always blocks" in reason(write(tmp, "src/allowed.txt")), "a bad config fails closed and says why"


def test_scope_warn_records_and_lets_the_write_through(tmp):
    (tmp / "proj/.ultra_flow/config.toml").write_text('[modules.scope]\nmode = "warn"\n')
    approve(tmp)
    assert write(tmp, "src/forbidden.txt") is None
    entry = json.loads(modules.report_path(tmp / "proj/.ultra_flow", "demo-k3f9").read_text().splitlines()[0])
    assert entry["module"] == "scope" and "src/forbidden.txt" in entry["reason"]


def test_scope_off_does_not_run(tmp):
    (tmp / "proj/.ultra_flow/config.toml").write_text('[modules.scope]\nmode = "off"\n')
    approve(tmp)
    assert write(tmp, "src/forbidden.txt") is None
    assert not modules.report_path(tmp / "proj/.ultra_flow", "demo-k3f9").exists()


def test_subagent_is_told_to_report_to_the_orchestrator(tmp):
    r = reason(write(tmp, "src/allowed.txt", agent_id="a1"))
    assert r.startswith("stop and report this denial to the orchestrator: ") and "uf approve" not in r


def test_any_approved_open_change_admits_its_files(tmp):
    other = tmp / "proj/.ultra_flow/changes/other-a1b2"
    other.mkdir()
    c = json.loads((tmp / "proj" / CHANGE / "contract.json").read_text())
    c["name"], c["tasks"][0]["files"] = "other-a1b2", ["src/other.txt"]
    state.write_json(other / "contract.json", c)
    approve(tmp)
    assert write(tmp, "src/allowed.txt") is None
    assert "outside Files" in reason(write(tmp, "src/other.txt"))
