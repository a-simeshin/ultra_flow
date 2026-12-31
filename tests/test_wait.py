import json
import subprocess
from datetime import datetime

import test_status
from test_status import uf

from ultra_flow import journal, state, wait

repo = test_status.repo


def test_next_estimates(repo):
    directory = repo / ".ultra_flow"
    state.write_json(directory / "changes/demo/contract.json", {"schema_version": 1, "class": "M", "tasks": []})
    journal.append(directory, "demo", "verify")
    assert wait.estimate("ci", "M", state_dir=directory) == (480, False)
    assert "about 8 minutes (first guess)" in uf(repo, "next")
    assert json.loads(uf(repo, "next", "--json"))["estimate"] == {"seconds": 480, "source": "wait_defaults"}

    runs = state.runs_dir(directory)
    runs.mkdir()
    with (runs / "steps.jsonl").open("w") as f:
        for seconds in (60, 120, 600):
            f.write(json.dumps({"step": "ci", "size": "M", "started": "2026-01-01T00:00:00Z", "seconds": seconds}) + "\n")
    assert wait.estimate("ci", "M", state_dir=directory) == (120, True)
    result = json.loads(uf(repo, "next", "demo", "--json"))
    assert result["estimate"] == {"seconds": 120, "source": "history"}
    assert result["next"] == uf(repo, "next").strip()
    assert "about 2 minutes" in result["next"] and "first guess" not in result["next"]


def test_last_ten_matching_records(repo, monkeypatch):
    monkeypatch.chdir(repo)
    assert wait.estimate("module_test", "S") == (None, False)
    ticks = iter(t for seconds in (*range(11), 999, 999) for t in (0, seconds))
    monkeypatch.setattr(wait, "monotonic", lambda: next(ticks))
    for _ in range(11):
        with wait.timed("ci", "S"):
            pass
    for step, size in [("ci", "M"), ("module_test", "S")]:
        with wait.timed(step, size):
            pass
    assert wait.estimate("ci", "S") == (5.5, True)


def test_module_test_records_ignored_timing(repo):
    uf(repo, "new", "module", "example")
    result = subprocess.run(["uf", "-C", str(repo), "module", "test", "example"], capture_output=True, text=True, check=False)
    assert result.returncode == 1 and "fixtures/fail: expected fail, got pass" in result.stdout
    path = repo / ".ultra_flow/runs/steps.jsonl"
    record = json.loads(path.read_text())
    assert record.keys() == {"step", "size", "started", "seconds"}
    assert record["step"] == "module_test" and record["size"] == "XS"
    assert datetime.fromisoformat(record["started"]).tzinfo and record["seconds"] >= 0
    subprocess.run(["git", "check-ignore", "-q", ".ultra_flow/runs/steps.jsonl"], cwd=repo, check=True)
