import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from test_hook import approve

from ultra_flow.hooks import fast, runner

DIR = Path(__file__).parent / "dialects"
EVENTS = sorted(DIR.glob("*/*-PreToolUse-*.json"))
# ExitPlanMode (context) and Skill (routing) are handed to the runner (tests/test_plan_mode.py, tests/test_routing.py).
EVENTS = [p for p in EVENTS if not p.name.endswith(".expected.json") and "ExitPlanMode" not in p.name and "Skill" not in p.name]


def test_skill_takes_the_full_runner(tmp):
    runtime, stdin = load(DIR / "claude-code/S12-PreToolUse-Skill.json", tmp)
    assert fast.decide(runtime, "PreToolUse", stdin) is fast.SLOW
CONTRACT = "proj/.ultra_flow/changes/demo-k3f9/contract.json"


def load(path, tmp, target=None):
    e = json.loads(path.read_text().replace("@TMP@", str(tmp).replace("\\", "\\\\")))
    if target:
        e["tool_input"]["file_path"] = str(tmp / "proj" / target)
    return path.parent.name, json.dumps(e)


@pytest.mark.parametrize("approved", [False, True])
@pytest.mark.parametrize("target", [None, "src/allowed.txt", ".ultra_flow/config.toml"])
@pytest.mark.parametrize("path", EVENTS, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_fast_path_equals_slow_path_on_recorded_events(tmp, path, target, approved):
    if approved:
        approve(tmp)
    runtime, stdin = load(path, tmp, target if "read" not in path.name else None)
    slow = runner.run(runtime, "PreToolUse", stdin)  # also builds the snapshot
    decided = fast.decide(runtime, "PreToolUse", stdin)
    assert decided is not fast.SLOW, "with a fresh snapshot of built-in modules the fast path decides"
    assert decided == slow


def test_editing_the_contract_after_the_snapshot_is_seen_by_the_next_call(tmp):
    approve(tmp)
    runtime, stdin = load(DIR / "claude-code/S1-PreToolUse-Write.json", tmp, "src/allowed.txt")
    assert runner.run(runtime, "PreToolUse", stdin) is None
    assert fast.decide(runtime, "PreToolUse", stdin) is None
    contract = tmp / CONTRACT
    data = json.loads(contract.read_text())
    data["tasks"][0]["files"] = ["src/other.txt"]
    contract.write_text(json.dumps(data))
    assert fast.decide(runtime, "PreToolUse", stdin) is fast.SLOW, "a changed input makes the snapshot stale"
    out = subprocess.run(["uf", "hook", runtime, "PreToolUse"], input=stdin, capture_output=True, text=True, check=True).stdout
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_a_custom_pre_tool_module_takes_the_full_runner(tmp):
    approve(tmp)
    mod = tmp / "proj/.ultra_flow/modules/team-rule"
    mod.mkdir(parents=True)
    (mod / "module.toml").write_text('id = "team-rule"\ndescription = "x"\nevents = ["pre_tool"]\ncommand = ["true"]\n'
                                     'fail = "open"\ndefault_mode = "warn"\nfixtures = []\n')
    runtime, stdin = load(DIR / "claude-code/S1-PreToolUse-Write.json", tmp, "src/allowed.txt")
    runner.run(runtime, "PreToolUse", stdin)
    assert fast.decide(runtime, "PreToolUse", stdin) is fast.SLOW


def imported(tmp, stdin):
    r = subprocess.run([sys.executable, "-X", "importtime", "-m", "ultra_flow.cli", "hook", "claude-code", "PreToolUse"],
                       input=stdin, capture_output=True, text=True, check=True, env={**os.environ})
    return {line.rsplit("|", 1)[-1].strip() for line in r.stderr.splitlines() if "|" in line}


def test_the_hook_imports_no_heavy_module(tmp):
    approve(tmp)
    runtime, stdin = load(DIR / "claude-code/S1-PreToolUse-Write.json", tmp, "src/allowed.txt")
    runner.run(runtime, "PreToolUse", stdin)
    names = imported(tmp, stdin)
    assert "ultra_flow.hooks.fast" in names
    assert "ultra_flow.validators" not in names
    assert not names & {"tree_sitter", "ultra_flow.render", "ultra_flow.contract.openspec", "ultra_flow.hooks.runner", "ultra_flow.config"}


def test_reads_exit_before_project_resolution(tmp, monkeypatch):
    def never(_):
        raise AssertionError("a read resolved the project")

    monkeypatch.setattr(fast.project_, "find", never)
    read = json.dumps({"tool_name": "Read", "tool_input": {"file_path": "x"}, "cwd": str(tmp / "proj"), "session_id": "s"})
    assert fast.decide("claude-code", "PreToolUse", read) is None
