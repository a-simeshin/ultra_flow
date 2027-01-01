import sys

from test_init_apply import approve, uf_init
from test_init_propose import project, propose

from ultra_flow.principles import config as selection
from ultra_flow.project import Project
from ultra_flow.run import run_project_command


def test_layer_map_and_tiers_survive_apply(tmp_path):
    root = project(tmp_path)
    for name in ("src/app/ports", "src/app/adapters", "src/app/services", "src/domain",
                 "tests/support/memory", "tests/fakes", "tests/contract", "tests/unit",
                 "tests/integration", "tests/e2e", ".venv/ports"):
        (root / name).mkdir(parents=True)
    data, _ = propose(root)
    assert data["layers"] == {
        "ports": ["src/app/ports/**"], "adapters": ["src/app/adapters/**"],
        "service": ["src/app/services/**", "src/domain/**"],
        "fakes": ["tests/fakes/**", "tests/support/**", "tests/support/memory/**"],
        "contract_command": "pytest tests/contract",
    }
    assert data["tests"] == {
        "fast_command": "pytest tests/unit", "slow_command": "pytest tests/e2e tests/integration",
        "slow_paths": ["tests/e2e/**", "tests/integration/**"], "fast_budget_s": 1.0, "command_timeout_s": 900,
    }
    assert isinstance(data["tests"]["fast_budget_s"], float)
    approve(root, tmp_path)
    result = uf_init(root, "--apply")
    assert result.returncode == 0, result.stderr
    written = selection.read(root / ".ultra_flow")
    for key in ("layers", "tests"):
        assert written[key] == data[key]


def test_ci_markers_take_priority_over_directory_guesses(tmp_path):
    root = project(tmp_path)
    (root / "tests/unit").mkdir(parents=True)
    (root / ".gitlab-ci.yml").write_text("""job:
  script:
    - uv run pytest -m slow
    - uv run pytest -m "not slow"
""")
    data, _ = propose(root)
    settings = data["tests"]
    assert settings["fast_command"] == 'uv run pytest -m "not slow"'
    assert settings["slow_command"] == "uv run pytest -m slow"


def test_repeated_setup_keeps_custom_settings_and_watchdog(tmp_path):
    root = project(tmp_path)
    state = root / ".ultra_flow"
    state.mkdir()
    (state / selection.FILE).write_text('[layers]\nports = ["api/**"]\n[tests]\nfast_budget_s = 0.25\ncommand_timeout_s = 1\n')
    data, _ = propose(root)
    assert data["layers"]["ports"] == ["api/**"]
    assert data["tests"]["fast_budget_s"] == 0.25
    assert data["tests"]["command_timeout_s"] == 1
    result = run_project_command(Project(root, state), "slow", [sys.executable, "-c", "import time; time.sleep(2)"])
    assert result.exit_code == 124
