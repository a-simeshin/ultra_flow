import json

import pytest
import test_gate_b1
from test_b1_count import commit, git, write
from test_gate_b1 import CHANGE, uf

from ultra_flow import modules
from ultra_flow.modules import testing
from ultra_flow.principles.registry import PRINCIPLES

repo = test_gate_b1.repo


@pytest.fixture
def based(repo):
    path = repo / ".ultra_flow/changes" / CHANGE / "contract.json"
    contract = json.loads(path.read_text())
    contract["base_sha"] = git(repo, "rev-parse", "HEAD")
    path.write_text(json.dumps(contract))


def refs(repo):
    return git(repo, "for-each-ref", "--format=%(refname) %(objectname)")


def build(repo):
    write(repo, "src/allowed.txt", "product\n")
    commit(repo)
    return refs(repo)


def test_commit_on_default_branch_fails(repo, based):
    before = build(repo)
    result = uf(repo, "scope", CHANGE)
    branch = git(repo, "branch", "--show-current")
    assert result.returncode == 1 and f"A4: builder committed on {branch}" in result.stdout
    assert "git reset --keep" in result.stdout and f"git branch {CHANGE}" in result.stdout
    assert refs(repo) == before  # uf never rewrites history


def test_commit_on_change_branch_passes(repo, based):
    git(repo, "switch", "-qc", CHANGE)
    build(repo)
    assert "A4" not in uf(repo, "scope", CHANGE).stdout


def test_off(repo, based):
    write(repo, ".ultra_flow/principles.toml", '[principles.A4]\nenabled = true\nmode = "off"\n')
    build(repo)
    assert "A4" not in uf(repo, "scope", CHANGE).stdout


def test_task_start_needs_the_change_branch(repo):
    result = uf(repo, "task", CHANGE, "1", "start")
    assert result.returncode == 1 and f"git switch -c {CHANGE}" in result.stderr
    git(repo, "switch", "-qc", CHANGE)
    assert uf(repo, "task", CHANGE, "1", "start").returncode == 0


def test_a4_module():
    module = modules.discover()["a4"]
    assert module.default_mode == next(p.default_mode for p in PRINCIPLES if p.id == "A4")
    assert testing.run(module) == []
