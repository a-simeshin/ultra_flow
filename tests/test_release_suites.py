import json
import shutil
from pathlib import Path

import pytest

from ultra_flow import __version__
from ultra_flow.cli import main

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def repo(tmp_path):
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    (tmp_path / "bench/results").mkdir(parents=True)
    (tmp_path / "bench/release-suites.toml").write_text('suites = ["coexist"]\n')
    return tmp_path


def result(repo, **over):
    r = {"suite": "coexist", "uf_version": __version__, "date": "2027-01-01", "pass": True, "failures": []}
    (repo / "bench/results/coexist.json").write_text(json.dumps({**r, **over}))


def check(repo, *extra):
    return main(["-C", str(repo), "release", "--check", *extra])


def test_missing_result_blocks_the_release(repo, capsys):
    assert check(repo) == 1
    assert "coexist: no result" in capsys.readouterr().err


def test_failing_result_blocks_the_release(repo, capsys):
    result(repo, **{"pass": False, "failures": ["superpowers/S3: fail"]})
    assert check(repo) == 1
    assert "coexist: failed superpowers/S3: fail" in capsys.readouterr().err


def test_result_for_another_version_blocks_the_release(repo, capsys):
    result(repo, uf_version="0.0.1")
    assert check(repo) == 1
    assert "coexist: result is for uf 0.0.1" in capsys.readouterr().err


def test_passing_result_lets_the_release_through(repo):
    result(repo)
    assert check(repo) == 0


def test_pull_requests_skip_the_suites(repo):
    assert check(repo, "--skip-suites") == 0


def test_release_workflow_runs_the_full_check():
    release = (ROOT / ".github/workflows/release.yml").read_text()
    assert "uf release --check\n" in release
    assert release.index("uf release --check") < release.index("uv build")
