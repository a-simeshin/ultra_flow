import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
from test_hook import event, run

from ultra_flow import state

FIXTURES = Path(__file__).parent / "fixtures/projects"


def project(tmp_path, name="python", git=True):
    root = shutil.copytree(FIXTURES / f"init-{name}", tmp_path / "example")
    if git:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    return root


def propose(root):
    result = subprocess.run(["uf", "init", "--propose", "-C", str(root)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    proposal = root / ".ultra_flow/setup.proposed.toml"
    return tomllib.loads(proposal.read_text()), result.stdout


def test_make_checks_and_defaults(tmp_path):
    root = project(tmp_path)
    data, output = propose(root)
    entry, = data["paths"]
    assert entry["profile"] == "software" and entry["glob"] == "**"
    assert entry["check"] == {"fast": "make test", "full": "make check"}
    for kind in ("fast", "full"):
        result = entry["results"]["check"][kind]
        assert result["exit_code"] == 0 and result["duration"] > 0
    assert data["principles"]["A1"]["enabled"]
    assert not data["principles"]["B11"]["enabled"]
    assert "Next" in output and "make check" in output
    assert not (root / ".ultra_flow/principles.toml").exists()


def test_non_git_stops_before_checks(tmp_path, monkeypatch):
    root = project(tmp_path, "unknown", git=False)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.resolve()))
    data, output = propose(root)
    assert data["items"] == ["git init"] and "git init" in output
    assert not (root / "runs.txt").exists()
    assert not (root / ".git").exists()


def test_unknown_stack_runs_shared_command_once(tmp_path):
    root = project(tmp_path, "unknown")
    data, _ = propose(root)
    assert data["paths"][0]["check"] == {"fast": "make test", "full": "make test"}
    assert (root / "runs.txt").read_text().splitlines() == ["ran"]


@pytest.mark.parametrize("edited", [False, True])
def test_phrase_bound_to_normalized_proposal(tmp_path, edited):
    root = project(tmp_path)
    _, output = propose(root)
    directory = root / ".ultra_flow"
    pending = directory / "runs/setup-pending.json"
    request = state.read_json(pending)
    phrase = f"approve setup {request['nonce']}"
    assert phrase in output
    path = directory / "setup.proposed.toml"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert state.content_hash([path]) == request["hash"]
    if edited:
        path.write_bytes(path.read_bytes() + b"# changed\n")
    payload = event("claude-code-S1-UserPromptSubmit-prompt.json", tmp_path) | {"cwd": str(root)}
    run("claude-code", "UserPromptSubmit", payload | {"prompt": phrase + " but change the checks"})
    assert state.read_json(pending)["status"] == "pending"
    run("claude-code", "UserPromptSubmit", payload | {"prompt": phrase})
    assert state.read_json(pending)["status"] == ("pending" if edited else "approved")
    assert not (directory / "principles.toml").exists()


def test_package_scripts_and_published_warning(tmp_path):
    root = project(tmp_path, "node")
    path = root / ".ultra_flow/principles.toml"
    path.parent.mkdir()
    original = "[principles.B11]\nenabled = true\n"
    path.write_text(original)
    data, output = propose(root)
    assert data["paths"][0]["lint"] == "npm run lint"
    assert "signatures only" in output
    assert path.read_text() == original


def test_mixed_profiles_and_test_roots(tmp_path):
    root = project(tmp_path)
    for name in ("web/src/App.vue", "dags/job.py", "reports/a.ipynb", "docs/adr/1.md", "models/dvc.yaml",
                 "specs/login.feature", "docs/prd/login.md", "ops/service.yaml", "integration-tests/test.py"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("apiVersion: v1\nkind: Service\n" if name.endswith("yaml") else "")
    data, _ = propose(root)
    assert set(data["profiles"]) == {"software", "ui", "data", "analytics", "architecture", "ml", "qa", "product", "infra"}
    assert "integration-tests/**" in data["b1"]["exclude"]
    assert set(data["principles"]["B1"]["explanation"]) == set(data["profiles"])
    assert len(list((root / ".ultra_flow/runs/commands").glob("*.log"))) == 2


def test_markdown_only(tmp_path):
    root = project(tmp_path, "unknown")
    (root / "Makefile").unlink()
    (root / "README.md").write_text("# Guide\n")
    data, _ = propose(root)
    assert data["profiles"] == ["docs"]
    assert "*.md" not in data["b1"]["exclude"]


def test_other_command_sources_and_failure_reporting(tmp_path):
    root = project(tmp_path)
    (root / "Makefile").unlink()
    workflows = root / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("steps:\n  - run: make test\n  - run: |\n      make lint\n")
    (root / ".gitlab-ci.yml").write_text("job:\n  script:\n    - make check\n")
    (root / "README.md").write_text("```bash\n$ make bootstrap\n```\n")
    (root / "pyproject.toml").write_text('[tool.black]\n[tool.pytest.ini_options]\ntestpaths = ["verification"]\n')
    data, _ = propose(root)
    entry, = data["paths"]
    assert entry["check"] == {"fast": "make test", "full": "make check"}
    assert entry["results"]["check"]["fast"]["exit_code"] != 0
    assert (entry["lint"], entry["bootstrap"], entry["format"]) == ("make lint", "make bootstrap", "black --check .")
    assert "verification/**" in data["b1"]["exclude"]


def test_b10_requires_installed_plugin(tmp_path, monkeypatch):
    root = project(tmp_path)
    plugins = tmp_path / "claude/plugins"
    plugins.mkdir(parents=True)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(plugins.parent))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert "B10" not in propose(root)[0]["principles"]
    (plugins / "installed_plugins.json").write_text('{"plugins":{"okf-wiki@ultra-flow":[{"version":"1"}]}}')
    assert propose(root)[0]["principles"]["B10"]["enabled"]


def test_nested_ui_inherits_package_checks(tmp_path):
    root = project(tmp_path)
    web = root / "web"
    (web / "src").mkdir(parents=True)
    (web / "src/app.tsx").touch()
    (web / "package.json").write_text('{"private":true}')
    (web / "Makefile").write_text("test:\n\t@echo ran >> runs.txt\n")
    data, _ = propose(root)
    entries = {entry["path"]: entry for entry in data["paths"]}
    assert entries["web/src"]["check"] == entries["web"]["check"]
    assert (web / "runs.txt").read_text().splitlines() == ["ran"]
