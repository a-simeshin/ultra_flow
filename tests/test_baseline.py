import json
import subprocess
import sys

import pytest
from test_hook import CHANGE, approve, event, reason, run

from ultra_flow import baseline, junit
from ultra_flow.project import find

# check.full writes a JUnit report: `stable` always fails, `flaky` fails only on the first call (counter file).
CHECK = """
import os
from pathlib import Path
counter = Path(os.environ["UF_COUNTER"])
calls = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(calls))
flaky = "<failure/>" if calls == 1 else ""
Path("report.xml").write_text(f'<testsuite><testcase classname="t" name="stable"><failure/></testcase>'
                              f'<testcase classname="t" name="flaky">{flaky}</testcase>'
                              f'<testcase classname="t" name="ok"/></testsuite>')
raise SystemExit(1)
"""


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("UF_COUNTER", str(tmp_path / "counter"))
    root = tmp_path / "repo"
    state = root / ".ultra_flow"
    state.mkdir(parents=True)
    (root / "check.py").write_text(CHECK)
    (root / ".gitignore").write_text(".ultra_flow/runs/\nreport.xml\n")
    (state / "config.toml").write_text('[[paths]]\nglob = "**"\nprofile = "software"\n'
                                       f'check.fast = ["python", "-c", "pass"]\ncheck.full = {json.dumps([sys.executable, "check.py"])}\n'
                                       'check.junit = "report.xml"\n')
    git = ["git", "-c", "user.name=Test", "-c", "user.email=t@example.org"]
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run([*git, "commit", "-qm", "fixture"], cwd=root, check=True)
    return root


def calls(tmp_path):
    return int((tmp_path / "counter").read_text())


def test_stable_failure_is_known_and_flaky_is_proposed(repo, tmp_path):
    p = find(repo)
    sha = baseline.resolve(repo)
    data, hit = baseline.snapshot(p, sha)
    assert not hit and calls(tmp_path) == 2, "a failing command is rerun once"
    assert data["known"] == ["t::stable"] and data["flaky"] == ["t::flaky"]
    text = baseline.proposal(data, set())
    assert 'id = "t::flaky"' in text and "quarantine.toml" in text and "t::stable" not in text
    assert not (p.state / "quarantine.toml").exists(), "uf never writes quarantine.toml itself"
    assert subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=repo, capture_output=True, text=True,
                          check=True).stdout.count("worktree ") == 1, "the temporary worktree is removed"


def test_second_run_on_the_same_sha_uses_the_cache(repo, tmp_path):
    first = subprocess.run(["uf", "-C", repo, "baseline"], capture_output=True, text=True, check=True).stdout
    assert "1 known failures, 1 flaky" in first and "(cached)" not in first
    second = subprocess.run(["uf", "-C", repo, "baseline", "--sha", "main"], capture_output=True, text=True, check=True).stdout
    assert "(cached)" in second and calls(tmp_path) == 2, "the cached snapshot runs nothing"


def test_home_not_writable_falls_back_to_project_runs(repo, tmp_path, monkeypatch):
    blocked = tmp_path / "blocked"
    blocked.write_text("a file, so no cache directory can be created under it")
    monkeypatch.setenv("XDG_CACHE_HOME", str(blocked))
    p = find(repo)
    sha = baseline.resolve(repo)
    baseline.snapshot(p, sha)
    assert (p.state / "runs/baseline" / f"{sha}.json").is_file()
    assert baseline.snapshot(p, sha)[1] and calls(tmp_path) == 2


def test_new_failures_ignore_known_and_quarantined(tmp_path):
    (tmp_path / "quarantine.toml").write_text('schema_version = 1\n\n[[test]]\nid = "t::flaky"\nreason = "timing"\n'
                                              'added_by = "a"\nadded_at = "2027-01-01"\n')
    quarantined = baseline.quarantine(tmp_path)
    result = junit._result([junit.Test(f"t::{n}", n, "t", None, 0, "failed") for n in ("stable", "flaky", "new")])
    assert baseline.new_failures(result, {"known": ["t::stable"]}, quarantined) == ["t::new"]
    (tmp_path / "quarantine.toml").write_text('schema_version = 1\n[[test]]\nid = "t::x"\n')
    with pytest.raises(ValueError, match="reason"):
        baseline.quarantine(tmp_path)


def test_write_to_quarantine_outside_an_approved_change_is_denied(tmp):
    approve(tmp)
    write = event("claude-code-S1-PreToolUse-Write.json", tmp)
    write["tool_input"]["file_path"] = str(tmp / "proj/.ultra_flow/quarantine.toml")
    assert "quarantine.toml is changed only through an approved change" in reason(run("claude-code", "PreToolUse", write))
    contract = tmp / "proj" / CHANGE / "contract.json"
    c = json.loads(contract.read_text())
    c["tasks"][0]["files"].append(".ultra_flow/quarantine.toml")
    contract.write_text(json.dumps(c))
    approve(tmp)
    assert run("claude-code", "PreToolUse", write) is None, "inside Files of the approved change the write is allowed"


def test_doctor_a2_computes_the_baseline(repo, tmp_path):
    out = subprocess.run(["uf", "-C", repo, "doctor", "--json"], capture_output=True, text=True, check=False).stdout
    row = next(r for r in json.loads(out)["checks"] if r["id"] == "A2")
    assert row["status"] == "ok" and "1 known failures" in row["detail"]  # A1 ran check.full first: flaky already passed
    assert baseline.cached(find(repo), baseline.resolve(repo))
