import json
import subprocess

import test_status
from conftest import READY
from test_hook import event, reason, run

from ultra_flow import approval
from ultra_flow.principles import config

repo = test_status.repo


def select_a1(state_dir):
    entry = {"enabled": True, "mode": "block", "selected_by": "team", "selected_at": "2027-01-01"}
    off = {**entry, "enabled": False, "mode": "off"}  # uf done then needs no CI
    config.write(state_dir, {"schema_version": 1, "principles": {"A1": entry, "A5": off, "A6": off, "B9": off}})  # A5 and A6 have their own tests


def uf(repo, *args):
    return subprocess.run(["uf", "-C", str(repo), *args], capture_output=True, text=True, check=False)


def make_readiness(contract_path, fixes=("A1",)):
    c = json.loads(contract_path.read_text())
    contract_path.write_text(json.dumps({**c, "kind": "readiness", "fixes": list(fixes)}))


def test_normal_change_is_refused_while_a1_fails(repo):
    select_a1(repo / ".ultra_flow")
    assert uf(repo, "contract", "demo").returncode == 0
    r = uf(repo, "approve", "--request", "demo")
    assert r.returncode == 1 and "Level A principles fail: A1" in r.stderr and "uf init --readiness" in r.stderr
    make_readiness(repo / ".ultra_flow/changes/demo/contract.json", ["A1", "A3"])
    assert "fixes = ['A1']" in uf(repo, "approve", "--request", "demo").stderr, "fixes must equal the failing set"
    make_readiness(repo / ".ultra_flow/changes/demo/contract.json")
    assert uf(repo, "approve", "--request", "demo").returncode == 0
    assert uf(repo, "approve", "--record", "demo", "--by", "command").returncode == 0
    assert uf(repo, "task", "demo", "1", "start").returncode == 0


def test_build_start_is_refused_when_a1_starts_failing(repo):
    (repo / ".ultra_flow/config.toml").write_text(READY)
    select_a1(repo / ".ultra_flow")
    uf(repo, "contract", "demo")
    assert uf(repo, "approve", "--request", "demo").returncode == 0
    assert uf(repo, "approve", "--record", "demo", "--by", "command").returncode == 0
    (repo / ".ultra_flow/config.toml").write_text(READY.replace('"pass"', '"raise SystemExit(1)"'))
    r = uf(repo, "task", "demo", "1", "start")
    assert r.returncode == 1 and "Level A principles fail: A1" in r.stderr


def test_readiness_report_and_done(repo):
    select_a1(repo / ".ultra_flow")
    uf(repo, "contract", "demo")
    make_readiness(repo / ".ultra_flow/changes/demo/contract.json")
    (repo / "a").write_text("x\n")
    r = uf(repo, "scope", "demo")
    assert "Weakened guarantees: readiness change, A1 warn, B3 warn" in r.stdout
    r = uf(repo, "done", "demo")
    assert r.returncode == 1 and "Level A still fails: A1" in r.stderr
    (repo / ".ultra_flow/config.toml").write_text(READY)
    assert uf(repo, "done", "demo").returncode == 0


def test_files_and_approval_stay_enforced(tmp):
    state_dir = tmp / "proj/.ultra_flow"
    select_a1(state_dir)
    make_readiness(state_dir / "changes/demo-k3f9/contract.json")
    write = event("claude-code-S1-PreToolUse-Write.json", tmp)
    assert run("claude-code", "PreToolUse", write) is not None, "no approval yet: the write is denied"
    approval.request(state_dir, "demo-k3f9")
    approval.record(state_dir, "demo-k3f9", "command", "test")
    assert "outside Files" in reason(run("claude-code", "PreToolUse", write))
