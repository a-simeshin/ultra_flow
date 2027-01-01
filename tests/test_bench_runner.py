import json
import os
import shlex
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

BENCH = Path(__file__).resolve().parents[1] / "bench"


@pytest.fixture
def bench(tmp_path):
    for name in ("run.py", "live.py", "metrics.py", "prices.toml"):
        shutil.copy(BENCH / name, tmp_path)
    shutil.copytree(BENCH / "configs", tmp_path / "configs")
    shutil.copytree(BENCH / "tasks/demo", tmp_path / "tasks/demo")
    return tmp_path


def invoke(bench, config, script, *args):
    fake = bench / "fake.py"
    fake.write_text(script)
    command = [sys.executable, str(bench / "run.py"), "--runtime", "claude-code", "--config", config,
               "--command", shlex.join([sys.executable, str(fake)]), *args]
    return subprocess.run(command, cwd=bench, text=True, capture_output=True, check=True,
                          env={**os.environ, "HOME": str(bench), "PYTHONPATH": str(BENCH.parent / "src")}).stdout


def test_repeats(bench):
    spec = tomllib.loads((bench / "tasks/demo/task.toml").read_text())
    output = invoke(bench, "bare", """
import os, subprocess, sys
from pathlib import Path

home = Path(os.environ['XDG_CACHE_HOME'])
home.mkdir(exist_ok=True)
assert not (home / 'marker').exists()
(home / 'marker').touch()
assert not Path('hidden').exists()
assert not Path('.ultra_flow').exists()
assert 'a - b' in Path('calculator.py').read_text()
print(subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip())
print(sys.argv[1])
Path('calculator.py').write_text('def add(a, b): return a + b')
""", "--task", "demo", "--repeat", "2")
    results = bench / "results"
    log, = results.glob("runs-*.jsonl")
    assert output == log.read_text()
    records = [json.loads(line) for line in output.splitlines()]
    assert len(records) == 2
    assert records[0]["raw"] != records[1]["raw"]
    for repeat, record in enumerate(records, 1):
        raw = record.pop("raw")
        assert record.pop("wall_seconds") > 0
        assert record.pop("tokens")["estimated"] is True
        assert record.pop("cost_usd")["estimated"] is True
        assert record == {"lines_added": 1, "scope_violations": [], "questions": 0,
                          "b1_decompositions": 0, "gate_catches": {}, "task": "demo", "config": "bare", "runtime": "claude-code", "repeat": repeat,
                          "exit": 0, "hidden_pass": 1, "hidden_total": 1}
        assert (results / raw["runtime"]).read_text().splitlines() == [spec["sha"], spec["prompt"]]
        assert "OK" in (results / raw["hidden"]).read_text()


def test_auto_and_failed_runtime(bench):
    output = invoke(bench, "uf", """
import os, sys
from pathlib import Path

marker = Path(os.environ['XDG_CACHE_HOME'] + '-auto')
if sys.argv[1] == '/ultra_flow:auto':
    marker.touch()
else:
    assert marker.exists() and '--continue' in sys.argv
    sys.exit(7)
""", "--task", "all")
    records = [json.loads(line) for line in output.splitlines()]
    assert len(records) == 5
    assert all((r["exit"], r["hidden_pass"], r["hidden_total"]) == (7, 0, 1) for r in records)


def test_git_checkout_uses_pin_instead_of_latest_commit(bench):
    task = bench / "tasks/demo"
    repo = task / "repo"

    def git(*args):
        return subprocess.check_output(["git", "-c", "user.name=test", "-c", "user.email=t@t",
                                        "-c", "commit.gpgsign=false", *args], cwd=repo, text=True).strip()

    git("init", "-q")
    git("add", "calculator.py")
    git("commit", "-qm", "Initial fixture")
    pinned = git("rev-parse", "HEAD")
    (repo / "calculator.py").write_text("def add(a, b): return a + b")
    git("commit", "-qam", "Later fix")
    manifest = task / "task.toml"
    content = manifest.read_text()
    manifest.write_text(content.replace(tomllib.loads(content)["sha"], pinned))
    record = json.loads(invoke(bench, "bare", "print('unchanged')", "--task", "demo", "--repeat", "1"))
    assert record["exit"] == 0
    assert record["hidden_pass"] == 0
    assert "AssertionError" in (bench / "results" / record["raw"]["hidden"]).read_text()


@pytest.mark.parametrize("name", [
    "bare", "superpowers", "pocock", "gsd", "openspec", "uf",
    "uf-ponytail", "uf-no-ponytail", "uf-impeccable", "uf-no-impeccable",
])
def test_demo_config(bench, name):
    record = json.loads(invoke(bench, name, """
import sys
from pathlib import Path
print(sys.argv[1:])
if sys.argv[1] != '/ultra_flow:auto':
    Path('calculator.py').write_text('def add(a, b): return a + b')
""", "--task", "demo", "--repeat", "1"))
    assert record["config"] == name
    assert record["exit"] == 0 and record["hidden_pass"] == 1
    log = (bench / "results" / record["raw"]["runtime"]).read_text()
    assert "Fix add(a, b)" in log
    assert ("/ultra_flow:auto" in log) == name.startswith("uf")
    assert ("--continue" in log) == name.startswith("uf")


def test_runtime_descriptor_selects_transcript_before_hidden_checks(bench):
    record = json.loads(invoke(bench, "bare", """
import json, os
from pathlib import Path

log = Path(os.environ["UF_SPY_LOG"])
session = log.with_name("session.jsonl")
session.write_text(json.dumps({"type": "assistant", "message": {
    "content": "Proceed?", "model": "claude-sonnet-4-6", "usage": {"input_tokens": 9, "output_tokens": 2}}}))
log.write_text(json.dumps({"transcript_path": str(session)}))
Path("extra.txt").write_text("one")
print("Done.")
""", "--task", "demo", "--repeat", "1"))
    assert record["tokens"]["source"] == "transcript"
    assert record["tokens"]["total"] == 11
    assert record["cost_usd"] == {"estimated": False, "value": 57 / 1e6}
    assert record["questions"] == 1
    assert record["scope_violations"] == ["extra.txt"]
    assert record["lines_added"] == 1
    assert record["hidden_pass"] == 0
