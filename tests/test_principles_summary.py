import subprocess

import test_status
from conftest import READY
from test_status import uf

from ultra_flow import project
from ultra_flow.next import render
from ultra_flow.principles import config

repo = test_status.repo


def select(repo, **modes):
    entries = {
        pid: {"enabled": mode != "off", "mode": mode, "selected_by": "team", "selected_at": "2026-12-31"}
        for pid, mode in modes.items()
    }
    config.write(repo / ".ultra_flow", {"schema_version": 1, "principles": entries})


def test_summary_at_handoff(repo):
    select(repo, B8="off", A1="block", A5="off", A6="off", B5="off", B11="block", T11="block", T12="block", T13="block")
    # A1 is on in block mode: the project must pass it, or only a readiness change may be approved.
    (repo / ".ultra_flow/config.toml").write_text(READY)
    line = "Principles: 27 enabled, A3, A5, A6, B5 and B8 disabled"  # unlisted principles keep their defaults
    assert subprocess.check_output(["uf", "principles", "summary", "-C", repo], text=True) == line + "\n"
    uf(repo, "contract", "demo")
    assert line in uf(repo, "approve", "--request", "demo").splitlines()
    assert render(project.find(repo), "demo").splitlines().count(line) == 1


def test_warn_counts_as_enabled(repo):
    select(repo, A1="warn", B5="warn", B8="warn", A3="block", T11="block", T12="block", T13="block")
    assert uf(repo, "principles", "summary") == "Principles: 32 enabled, none disabled, A1, B5, B8 and B11 warn\n"


def test_registry_defaults(repo):
    assert uf(repo, "principles", "summary") == (
        "Principles: 26 enabled, A3, B5, B8, T11, T12 and T13 disabled, B11 warn (defaults)\n"
    )
