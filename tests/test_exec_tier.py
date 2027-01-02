import json

import pytest
from test_plan_exec import FIXTURES, copy

from ultra_flow import runtimes
from ultra_flow.cli import main
from ultra_flow.exec_tier import tier

# Every descriptor in src/ultra_flow/runtimes/: tier 1 needs a verified engine, parallel a verified isolation.
EXPECTED = {
    "claude-code": {"tier": 1, "parallel": True},
    "codex": {"tier": 2, "parallel": False},
    "gemini": {"tier": 2, "parallel": False},
    "gigacode": {"tier": 2, "parallel": False},
    "hermes": {"tier": 2, "parallel": False},
    "opencode": {"tier": 2, "parallel": False},
    "qwen-code": {"tier": 2, "parallel": False},
    "zcode": {"tier": 2, "parallel": False},
}


def test_table_covers_every_descriptor():
    assert set(EXPECTED) == set(runtimes.load_all())


@pytest.mark.parametrize("rt", sorted(EXPECTED))
def test_tier_per_descriptor(rt):
    assert tier(runtimes.load(rt)) == EXPECTED[rt]


def test_uf_run_is_tier_3_parallel():
    assert tier(runtimes.load("gigacode"), run=True) == {"tier": 3, "parallel": True}


def exec_tier(project, capsys, *extra):
    code = main(["-C", str(project), "exec-tier", "demo", "--runtime", "claude-code", *extra])
    out = capsys.readouterr()
    return code, out.out, out.err


def test_cli_m_change(capsys):
    code, out, _ = exec_tier(FIXTURES / "plan-diamond", capsys)
    assert code == 0
    assert json.loads(out) == {"change": "demo", "runtime": "claude-code", "class": "M", "tier": 1, "parallel": True}


def test_cli_s_change_skips_the_machinery(tmp_path, capsys):
    code, out, _ = exec_tier(copy(tmp_path, **{"class": "S"}), capsys)
    assert code == 0 and json.loads(out)["tier"] is None


def test_cli_l_change_is_refused(tmp_path, capsys):
    code, _, err = exec_tier(copy(tmp_path, **{"class": "L"}), capsys)
    assert code == 1 and "decompose" in err


def test_cli_unknown_runtime(capsys):
    code = main(["-C", str(FIXTURES / "plan-diamond"), "exec-tier", "demo", "--runtime", "nope"])
    assert code == 2 and "unknown runtime" in capsys.readouterr().err
