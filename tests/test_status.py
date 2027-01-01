import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import fake_tool

from ultra_flow import journal

FIXTURES = Path(__file__).parent / "fixtures/openspec"
TASKS = """- [ ] 1 Export data
  - Files: a, b
  - Tests: Export rows
- [ ] 2 Document export
  - Files: c
  - Tests: Export rows
"""


@pytest.fixture
def repo(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@e.org", "commit", "-qm", "init", "--allow-empty", "--no-gpg-sign"],
                   cwd=tmp_path, check=True)
    subprocess.run(["git", "switch", "-qc", "demo"], cwd=tmp_path, check=True)  # A4: builds run on the change branch
    (tmp_path / ".ultra_flow").mkdir()
    change = tmp_path / "openspec/changes/demo"
    shutil.copytree(FIXTURES / "valid", change)
    shutil.copytree(FIXTURES / "lint/clean", change, dirs_exist_ok=True)
    (change / "tasks.md").write_text(TASKS)
    fake_tool(tmp_path / "bin/openspec", "sys.exit(0)")
    monkeypatch.setenv("PATH", str(tmp_path / "bin") + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    return tmp_path


def uf(repo, *args):
    r = subprocess.run(["uf", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stderr
    return r.stdout


def state(repo):
    s = json.loads(uf(repo, "status", "--json"))[0]
    return f"{s['state']} {s['task']} of {s['tasks']}" if s["state"] == "building" else s["state"]


def test_commands_walk_the_states(repo):
    uf(repo, "contract", "demo")
    assert state(repo) == "grooming"
    uf(repo, "approve", "--request", "demo")
    assert state(repo) == "grooming", "a request alone does not approve"
    uf(repo, "approve", "--record", "demo", "--by", "command")
    assert state(repo) == "approved"
    uf(repo, "task", "demo", "1", "start")
    assert state(repo) == "building 1 of 2"
    uf(repo, "task", "demo", "1", "pass")
    uf(repo, "task", "demo", "2", "start")
    assert state(repo) == "building 2 of 2"
    s = json.loads(uf(repo, "status", "--json"))[0]
    assert s["change"] == "demo" and s["last_event"]["event"] == "task_start" and s["last_event"]["task"] == "2"
    assert "demo\tbuilding 2 of 2\tlast: task_start" in uf(repo, "status")


def test_park_resume_and_cancel(tmp_path):
    state_dir = tmp_path / ".ultra_flow"
    (state_dir / "changes/c").mkdir(parents=True)
    (state_dir / "changes/c/contract.json").write_text(json.dumps({"schema_version": 1, "tasks": [{"id": "1"}]}))
    for event in ("contract", "approved", "parked"):
        journal.append(state_dir, "c", event)
    assert journal.status(state_dir, "c")["state"] == "parked"
    journal.append(state_dir, "c", "resumed")
    assert journal.status(state_dir, "c")["state"] == "approved"
    journal.append(state_dir, "c", "cancelled")
    assert journal.open_changes(state_dir) == []


def test_concurrent_appends_keep_every_line_whole(tmp_path):
    code = ("import sys; from pathlib import Path; from ultra_flow import journal\n"
            "for i in range(100): journal.append(Path(sys.argv[1]), 'c', 'task_result', task=sys.argv[2], n=i, pad='x' * 512)")
    procs = [subprocess.Popen([sys.executable, "-c", code, str(tmp_path), str(w)]) for w in (1, 2)]
    assert all(p.wait() == 0 for p in procs)
    lines = journal.path(tmp_path, "c").read_text().splitlines()
    assert len(lines) == 200 and all(json.loads(line)["event"] == "task_result" for line in lines)


def test_unknown_task_is_refused(repo):
    uf(repo, "contract", "demo")
    r = subprocess.run(["uf", "-C", str(repo), "task", "demo", "9", "start"], capture_output=True, text=True, check=False)
    assert r.returncode == 1 and "no task '9'" in r.stderr
