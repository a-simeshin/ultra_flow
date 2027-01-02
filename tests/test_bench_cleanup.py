"""Bench runs leave no directory behind: a pass or an interruption removes it, a failure keeps only its artifacts."""

import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bench"))
import live


@pytest.fixture
def bench(tmp_path, monkeypatch):
    monkeypatch.setattr(live, "BENCH_TMP", tmp_path / "bench")
    monkeypatch.setattr(live, "FAILED", tmp_path / "failed")
    return tmp_path


def fake(outcome):
    def scenario_run(runtime, scenario, tmp, rec, report):
        (tmp / "output.txt").write_text("out")
        (tmp / "home/.cache").mkdir(parents=True)
        (tmp / "home/.cache/big").write_text("x")
        if outcome == "interrupt":
            raise KeyboardInterrupt
        return outcome == "pass"
    return scenario_run


@pytest.mark.parametrize("outcome", ["pass", "fail", "interrupt"])
def test_run_removes_its_directory(bench, monkeypatch, outcome):
    monkeypatch.setattr(live, "scenario_run", fake(outcome))
    if outcome == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            live.run("hermes", "S1", keep=False)
    else:
        assert live.run("hermes", "S1", keep=False) is (outcome == "pass")
    assert not any((bench / "bench").iterdir())
    kept = list((bench / "failed").glob("*/output.txt")) if (bench / "failed").exists() else []
    assert len(kept) == (outcome != "pass")


def test_keep_keeps_the_whole_run_and_sweep_removes_stale_ones(bench, monkeypatch):
    monkeypatch.setattr(live, "scenario_run", fake("fail"))
    live.run("hermes", "S1", keep=True)
    run, = (bench / "bench").iterdir()
    assert (run / "home/.cache/big").is_file()
    live.sweep()
    assert run.exists()
    old = time.time() - live.STALE - 60
    os.utime(run, (old, old))
    live.sweep()
    assert not run.exists()


def test_read_only_trees_are_removed(bench):
    tree = live.mkdtemp("uf-tools-")
    (tree / "mod").mkdir()
    (tree / "mod/file").write_text("x")
    (tree / "mod").chmod(0o500)
    live.remove(tree)
    assert not tree.exists()
