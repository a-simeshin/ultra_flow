import json
import shutil
from pathlib import Path

import pytest

from ultra_flow import approval, state
from ultra_flow.cli import main

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests/fixtures/projects"
SCHEMA = json.loads((ROOT / "docs/reference/plan-exec.schema.json").read_text())


def plan_exec(project, capsys, change="demo"):
    code = main(["-C", str(project), "plan-exec", change])
    out = capsys.readouterr()
    return code, out.out, out.err


@pytest.mark.parametrize("name", ["plan-linear", "plan-diamond", "plan-overlap"])
def test_golden_plan(name, capsys):
    code, out, _ = plan_exec(FIXTURES / name, capsys)
    assert code == 0
    assert json.loads(out) == json.loads((FIXTURES / name / "plan.expected.json").read_text())


def test_waves_per_fixture(capsys):
    waves = {n: [w["tasks"] for w in json.loads(plan_exec(FIXTURES / f"plan-{n}", capsys)[1])["waves"]]
             for n in ("linear", "diamond", "overlap")}
    assert waves == {"linear": [["1"], ["2"], ["3"]], "diamond": [["1"], ["2", "3"], ["4"]], "overlap": [["1", "3"], ["2"]]}


def test_overlap_is_printed(capsys):
    assert "2 and 1 share shared.py: separate waves" in plan_exec(FIXTURES / "plan-overlap", capsys)[2]


def test_plan_matches_the_schema_shape(capsys):
    plan = json.loads(plan_exec(FIXTURES / "plan-diamond", capsys)[1])
    assert set(plan) == set(SCHEMA["required"])
    task_keys = set(SCHEMA["properties"]["tasks"]["items"]["required"])
    assert all(set(t) == task_keys for t in plan["tasks"])
    assert {w["isolation"] for w in plan["waves"]} == {"none", "worktree"}


def copy(tmp_path, **over):
    proj = tmp_path / "p"
    shutil.copytree(FIXTURES / "plan-diamond", proj)
    changes = proj / ".ultra_flow/changes/demo"
    if over:
        contract = changes / "contract.json"
        state.write_json(contract, {**state.read_json(contract), **over})
        h, cfg = approval.approval_hash(proj / ".ultra_flow", "demo")
        state.write_json(changes / "approval.json", {**state.read_json(changes / "approval.json"), "hash": h, "config_hash": cfg})
    return proj


def test_unapproved_change_is_refused(tmp_path, capsys):
    proj = copy(tmp_path)
    (proj / ".ultra_flow/changes/demo/approval.json").unlink()
    code, out, err = plan_exec(proj, capsys)
    assert (code, out) == (1, "")
    assert "change demo is not approved" in err


def test_edited_after_approval_is_refused(tmp_path, capsys):
    proj = copy(tmp_path)
    contract = proj / ".ultra_flow/changes/demo/contract.json"
    state.write_json(contract, {**state.read_json(contract), "limits": {"lines": 1}})
    assert plan_exec(proj, capsys)[0] == 1


def test_l_change_is_refused(tmp_path, capsys):
    code, _, err = plan_exec(copy(tmp_path, **{"class": "L"}), capsys)
    assert code == 1
    assert "class L is not built from one plan" in err


@pytest.mark.parametrize("cls", ["S", "XS"])
def test_small_change_is_one_task_for_the_main_agent(tmp_path, capsys, cls):
    code, out, err = plan_exec(copy(tmp_path, **{"class": cls}), capsys)
    plan = json.loads(out)
    assert code == 0
    assert plan["waves"] == [] and [t["id"] for t in plan["tasks"]] == ["main"]
    assert plan["tasks"][0]["files"] == ["core.py", "join.py", "left.py", "right.py"]
    assert "the main agent builds demo" in err


def test_dependency_cycle_is_refused(tmp_path, capsys):
    proj = copy(tmp_path)
    contract = proj / ".ultra_flow/changes/demo/contract.json"
    c = state.read_json(contract)
    c["tasks"][0]["depends"] = ["4"]
    proj = copy(tmp_path / "x", tasks=c["tasks"])
    code, _, err = plan_exec(proj, capsys)
    assert code == 1 and "cycle" in err
