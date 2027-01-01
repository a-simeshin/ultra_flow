import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import config

PROJECTS = Path(__file__).parent / "fixtures/projects"


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.delenv("ULTRA_FLOW", raising=False)


def select(root, settings=""):
    # These fixtures are plain directories without a committed checkout, so A6 cannot pass.
    (root / ".ultra_flow/principles.toml").write_text('[principles.A5]\nenabled = false\n[principles.A6]\nmode = "off"\n' + settings)


def fixture(tmp_path, name="green"):
    root = shutil.copytree(PROJECTS / f"doctor-{name}", tmp_path / "project", ignore=shutil.ignore_patterns("runs"))
    select(root)
    return root


def doctor(root, *args, code=0):
    result = subprocess.run(["uf", "doctor", "-C", root, *args], check=False, capture_output=True, encoding="utf-8")
    assert result.returncode == code, (result.stdout, result.stderr)
    return result.stdout


def test_v1_denies_product_even_with_cached_allow(tmp_path):
    root = fixture(tmp_path, "v1")
    marker = root / ".claude/hooks/change_gate.py"
    marker.unlink()

    def write(path):
        event = {"cwd": str(root), "tool_name": "Write", "tool_input": {"file_path": path}}
        return subprocess.check_output(["uf", "hook", "claude-code", "PreToolUse"], input=json.dumps(event), text=True)

    assert not write("app.py")
    marker.touch()
    for _ in range(2):
        verdict = json.loads(write("app.py"))["hookSpecificOutput"]
        assert verdict["permissionDecision"] == "deny"
        assert "uninstall.sh" in verdict["permissionDecisionReason"]
    assert not write("openspec/changes/plan.md")


def test_green(tmp_path):
    root = fixture(tmp_path)
    output = doctor(root)
    assert output.startswith("id | status")
    assert "A1 | ok" in output and "check.fast: python" in output and "check.full: python" in output
    logs = (root / ".ultra_flow/runs/commands").glob("*.log")
    assert sorted(p.read_text().strip() for p in logs) == ["fast", "full"]


def test_failure_names_log_and_runs_remaining_commands(tmp_path):
    root = fixture(tmp_path, "red")
    output = doctor(root, code=1)
    log = next((root / ".ultra_flow/runs/commands").glob("*-fast.log"))
    assert "A1 | fail" in output and "raise SystemExit(1)" in output and str(log.resolve()) in output
    assert next(log.parent.glob("*-full.log")).read_text().strip() == "full"


@pytest.mark.parametrize("setting", ["enabled = false", 'mode = "off"'])
def test_disabled_never_runs(tmp_path, setting):
    root = fixture(tmp_path, "red")
    select(root, f"[principles.A1]\n{setting}\n")
    assert "A1 | skip" in doctor(root)
    assert not (root / ".ultra_flow/runs/commands").exists()


def test_v1_once(tmp_path):
    root = fixture(tmp_path, "v1")
    (root / ".claude/hooks/validators").mkdir()
    output = doctor(root, code=1)
    assert "v1 | fail" in output and output.count("uninstall.sh") == 1 and "then run setup" in output


def test_weakened_json_and_language_fallback(tmp_path):
    root = fixture(tmp_path, "red")
    config.user_file().parent.mkdir(parents=True)
    config.user_file().write_text('[language]\nchat = "zz"\n[modules.approval]\nmode = "warn"\n')
    select(root, '[principles.A1]\nmode = "warn"\n')
    assert doctor(root).splitlines()[0] == "Weakened guarantees: approval warn"
    data = json.loads(doctor(root, "--json"))
    assert data["weakened"] == "Weakened guarantees: approval warn"
    assert [row["id"] for row in data["checks"]] == ["A1", "A2", "A3", "A4", "A5", "A6", "T11", "enforcement", "sources", "platform"]
    assert data["checks"][0]["status"] == "warn"
    assert all(set(row) == {"id", "status", "detail", "fix"} for row in data["checks"])


def test_multiple_paths_missing_check_and_config_round_trip(tmp_path):
    from ultra_flow import config_set

    root = fixture(tmp_path)
    path = root / ".ultra_flow/config.toml"
    path.write_text(path.read_text() + '[[paths]]\nglob = "docs/*"\nprofile = "docs"\ncheck.fast = "python -V"\n')
    before = config.load(path.parent)["paths"]
    config_set.set_value(path.parent, "modules.scope.mode", "block")
    assert config.load(path.parent)["paths"] == before
    output = doctor(root / ".ultra_flow", code=1)
    assert "docs docs/* check.full: missing" in output
    assert len(list((path.parent / "runs/commands").glob("*.log"))) == 3


@pytest.mark.parametrize(("files", "tools"), [
    (["ruff.toml"], ["Ruff"]),
    (["pyproject.toml"], ["Ruff"]),
    (["biome.json"], ["Biome"]),
    ([".prettierrc.json", ".eslintrc.js"], ["Prettier", "ESLint"]),
    (["rustfmt.toml", ".golangci.yml"], ["rustfmt", "golangci-lint"]),
    ([".editorconfig", "pom.xml", "eslint.config.js"], ["Spotless", "ESLint"]),
    ([".editorconfig", "build.gradle.kts", ".eslintrc"], ["Spotless", "ESLint"]),
])
def test_tooling(tmp_path, files, tools):
    root = fixture(tmp_path)
    select(root, '[principles.A3]\nenabled = true\nmode = "block"\n')
    for file in files:
        (root / file).write_text("[tool.ruff]" if file == "pyproject.toml" else "spotless")
    output = doctor(root)
    assert "A3 | ok" in output and all(tool in output for tool in tools)


def test_tooling_disabled_then_missing_linter(tmp_path):
    root = fixture(tmp_path)
    (root / "pyproject.toml").write_text("invalid toml")
    assert "A3 | skip" in doctor(root)
    (root / "pyproject.toml").unlink()
    (root / ".prettierrc").touch()
    select(root, '[principles.A3]\nmode = "block"\n')
    assert "A3 | fail | formatter: Prettier, linter: missing" in doctor(root, code=1)


def test_branch_detection_only(tmp_path):
    root = fixture(tmp_path)

    def git(*args):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    git("init", "-b", "master")
    git("-c", "user.name=Test", "-c", "user.email=t@example.org", "commit", "--allow-empty", "-m", "initial")
    assert "default: master, HEAD: master, on default: yes" in doctor(root)
    git("update-ref", "refs/remotes/origin/team/main", "HEAD")
    git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/team/main")
    assert "default: team/main, HEAD: master, on default: no" in doctor(root)


def test_runner(tmp_path):
    from ultra_flow.project import find
    from ultra_flow.run import run_project_command

    project = find(fixture(tmp_path))
    code = "import os, sys; print(os.environ['PYTHONUTF8'], os.path.isdir('.ultra_flow'), sys.argv[1], file=sys.stderr)"
    result = run_project_command(project, "literal", ["python", "-c", code, "a && b"], 5)
    assert result.exit_code == 0 and result.duration > 0
    assert result.log_path.read_text().strip() == "1 True a && b"
    result = run_project_command(project, "shell", "python -V && python -V", 5)
    assert result.exit_code == 0 and result.log_path.read_text().count("Python") == 2
    result = run_project_command(project, "slow", ["python", "-c", "import time; time.sleep(10)"], 0.1)
    assert result.exit_code == 124 and "timed out" in result.log_path.read_text()
    assert run_project_command(project, "missing", ["no-such-uf-command"], 5).exit_code == 127
