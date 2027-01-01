import json
import subprocess
import sys

import pytest
import test_scope
from test_hook import run

from ultra_flow import journal, junit, modules
from ultra_flow.modules import testing

repo = test_scope.repo
CHANGE = "demo-k3f9"


@pytest.fixture
def root(repo):
    root = repo / "proj"
    state = root / ".ultra_flow"
    contract = state / "changes" / CHANGE / "contract.json"
    data = json.loads(contract.read_text())
    data["tasks"][0]["files"] = ["a.py", "b.py", "web/app.ts"]
    contract.write_text(json.dumps(data))
    (state / "record.py").write_text("""
import json, sys
from pathlib import Path
name = sys.argv[1]
paths = sys.argv[2:] if name in ("format", "fast") else json.load(sys.stdin)["paths"]
with Path(".ultra_flow/runs/calls").open("a") as log:
    print(name, *paths, file=log)
print(json.dumps({"verdict": "fail" if Path(".ultra_flow/fail-" + name).exists() else "pass", "reason": name + " diagnostic"}))
""")
    command = [sys.executable, ".ultra_flow/record.py"]
    for name, ids in [("uf-python", ["ruff", "ty"]), ("uf-typescript", ["eslint"])]:
        pack = repo / name
        pack.mkdir()
        (pack / "pack.toml").write_text(f'name = "{name}"\nversion = "1"\nkind = "language"\n')
        (pack / "stack.toml").write_text(f"validators = {json.dumps(ids)}\n[commands]\n"
                                         f"format = {json.dumps(command + ['format'])}\n"
                                         f"check.fast = {json.dumps(command + ['fast'])}\n")
        subprocess.run(["uf", "-C", root, "pack", "add", pack], check=True)
        for mid in ids:
            directory = state / "modules" / mid
            directory.mkdir(parents=True)
            manifest = directory / "module.toml"
            manifest.write_text(f'id = "{mid}"\ndescription = "fixture"\nevents = ["task_end"]\n'
                                f'command = {json.dumps(command + [mid])}\n')
            testing.record(state, modules.load(manifest), True)
    (state / "config.toml").write_text(f"""
[[paths]]
path = "."
stacks = ["uf-python"]
format = {json.dumps(command + ["format", "{files}"])}
check.fast = {json.dumps(command + ["fast"])}
[[paths]]
path = "web"
stacks = ["uf-typescript"]
""")
    (root / "a.py").write_text("a")
    return root


def finish(root, result="pass"):
    return subprocess.run(["uf", "-C", root, "task", CHANGE, "1", result], capture_output=True, text=True, check=False)


def test_task_runs_only_owning_stack(root):
    result = finish(root)
    assert result.returncode == 0, result.stderr
    assert (root / ".ultra_flow/runs/calls").read_text().splitlines() == ["fast", "ruff a.py", "ty a.py"]
    entry = journal.read(root / ".ultra_flow", CHANGE)[-1]
    checks = junit.parse_json(json.dumps(entry["check.fast"]))
    assert checks.executed == 3 and checks.failed == 0


def test_blocking_failure_collects_remaining_results(root):
    (root / "b.py").touch()
    (root / ".ultra_flow/fail-ruff").touch()
    result = finish(root)
    assert result.returncode == 1 and "ruff diagnostic" in result.stderr
    entry = journal.read(root / ".ultra_flow", CHANGE)[-1]
    assert entry["result"] == "fail" and entry["check.fast"]["failed"] == 1
    assert (root / ".ultra_flow/runs/calls").read_text().splitlines() == ["fast", "ruff a.py b.py", "ty a.py b.py"]


@pytest.mark.parametrize(("runtime", "tool"), [("claude-code", "Edit"), ("gigacode", "write_file")])
def test_edit_formats_only_the_target(root, runtime, tool):
    (root / "b.py").touch()
    run(runtime, "PostToolUse", {"tool_name": tool, "cwd": str(root), "tool_input": {"file_path": "a.py"}})
    assert (root / ".ultra_flow/runs/calls").read_text().splitlines() == ["format a.py"]


def test_pack_commands_stay_off_and_failed_task_still_runs_validators(root):
    (root / "a.py").unlink()
    (root / "web").mkdir()
    (root / "web/app.ts").touch()
    run("claude-code", "PostToolUse", {"tool_name": "Write", "cwd": str(root), "tool_input": {"file_path": "web/app.ts"}})
    result = finish(root, "fail")
    assert result.returncode == 0, result.stderr
    assert (root / ".ultra_flow/runs/calls").read_text().splitlines() == ["eslint web/app.ts"]
    assert journal.read(root / ".ultra_flow", CHANGE)[-1]["result"] == "fail"


def test_warn_and_off_modes(root):
    with (root / ".ultra_flow/config.toml").open("a") as f:
        f.write('[modules.ruff]\nmode = "warn"\n[modules.ty]\nmode = "off"\n')
    (root / ".ultra_flow/fail-ruff").touch()
    result = finish(root)
    assert result.returncode == 0, result.stderr
    assert (root / ".ultra_flow/runs/calls").read_text().splitlines() == ["fast", "ruff a.py"]
    assert "ruff diagnostic" in modules.report_path(root / ".ultra_flow", CHANGE).read_text()


def test_failed_project_check_does_not_skip_validators(root):
    with (root / ".ultra_flow/config.toml").open("a") as f:
        f.write('[[paths]]\nglob = "**/*.py"\ncheck.fast = ["python", "-c", "raise SystemExit(7)"]\n')
    result = finish(root)
    assert result.returncode == 1 and "exit 7" in result.stderr
    assert (root / ".ultra_flow/runs/calls").read_text().splitlines() == ["fast", "ruff a.py", "ty a.py"]


JUNIT = """
import sys
from pathlib import Path
cases = "".join(f'<testcase classname="t" name="{n}"><failure/></testcase>' for n in sys.argv[1:])
Path("junit.xml").write_text(f'<testsuite><testcase classname="t" name="ok"/>{cases}</testsuite>')
raise SystemExit(1 if sys.argv[1:] else 0)
"""


@pytest.fixture
def per_test(root, tmp_path):
    """A glob check.fast that writes junit.xml with the failing tests given, and a cached baseline knowing t::old."""
    sha = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
    contract = root / ".ultra_flow/changes" / CHANGE / "contract.json"
    contract.write_text(json.dumps(json.loads(contract.read_text()) | {"base_sha": sha}))
    (root / ".ultra_flow/junit_fixture.py").write_text(JUNIT)
    subprocess.run([sys.executable, root / ".ultra_flow/junit_fixture.py", "old"], cwd=tmp_path, check=False)
    known = [t.id for t in junit.parse(tmp_path / "junit.xml").tests if t.outcome == "failed"]
    baseline = root / ".ultra_flow/runs/baseline" / f"{sha}.json"
    baseline.parent.mkdir(parents=True, exist_ok=True)
    baseline.write_text(json.dumps({"schema_version": 1, "sha": sha, "known": known, "flaky": []}))

    def configure(*failing):
        with (root / ".ultra_flow/config.toml").open("a") as f:
            f.write(f'[[paths]]\nglob = "**/*.py"\ncheck.junit = "junit.xml"\n'
                    f'check.fast = {json.dumps([sys.executable, ".ultra_flow/junit_fixture.py", *failing])}\n')
    return configure


def test_task_answers_only_for_new_failing_tests(root, per_test):
    per_test("old")
    result = finish(root)
    assert result.returncode == 0, result.stderr
    assert journal.read(root / ".ultra_flow", CHANGE)[-1]["check.fast"]["failed"] == 1  # still recorded


def test_new_failing_test_fails_the_task(root, per_test):
    per_test("old", "new")
    result = finish(root)
    failing = result.stderr.split("new failures ", 1)[1].split(" (log")[0]
    assert result.returncode == 1 and failing == "t::new"


def test_quarantined_test_does_not_fail_the_task(root, per_test):
    per_test("old", "new")
    (root / ".ultra_flow/quarantine.toml").write_text(
        'schema_version = 1\n[[test]]\nid = "t::new"\nreason = "flaky"\nadded_by = "me"\nadded_at = "2027-01-01"\n')
    result = finish(root)
    assert result.returncode == 0, result.stderr


def test_without_per_test_results_the_task_answers_for_the_command(root):
    with (root / ".ultra_flow/config.toml").open("a") as f:
        f.write('[[paths]]\nglob = "**/*.py"\ncheck.fast = ["python", "-c", "raise SystemExit(7)"]\n')
    assert "no per-test results" in finish(root).stderr
