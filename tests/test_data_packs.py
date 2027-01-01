import importlib.util
import shutil
from pathlib import Path

import pytest

from ultra_flow import formatting, modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol

PACKS = Path(__file__).resolve().parents[1] / "packs"
DATA = ("uf-pydata", "uf-pyspark", "uf-airflow")


@pytest.fixture(params=DATA)
def pack(request):
    return PACKS / request.param


def test_detect_framework(pack, tmp_path, capsys):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for name in ("uf-python", *DATA):
        assert main(["-C", str(root), "pack", "add", str(PACKS / name)]) == 0
    capsys.readouterr()
    stack = stacks.load(PACKS / "uf-python", pack)
    assert set(stack["validators"]) <= modules.discover(state).keys()
    assert stack["commands"]["lint"][:2] == ["ruff", "check"]
    if pack.name != "uf-airflow":
        assert stack["commands"]["typecheck"] == ["mypy", "."]
    assert stack["grammar"]["package"] == "tree-sitter-python"
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: uf-python, {pack.name}"
    if pack.name == "uf-pydata":
        for dep in ("jupyter", "torch"):
            (root / "pyproject.toml").write_text(f'[project]\ndependencies = ["{dep}"]')
            assert main(["-C", str(root), "stack", "detect"]) == 0
            assert capsys.readouterr().out.strip() == ".: uf-python, uf-pydata"


def test_doctor_checks_both_fixtures(pack, tmp_path, capsys):
    copy = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(copy)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(copy.rglob("junit.xml"))
    fixtures = copy / "fixtures"
    path = "dags/schedule_config.py" if pack.name == "uf-airflow" else "src/example.py"
    shutil.copyfile(fixtures / "passing" / path, fixtures / "failing" / path)
    assert main(["doctor", "--stack", str(copy)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


def validate(pack, name, root, path):
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    assert formatting._matching(root, [path], module.scope[0])
    request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", [path])
    return protocol.call(module, request, root, strict=True)


@pytest.mark.parametrize("stack,tool,path", [
    ("pydata", "mypy", "src/example.py"),
    ("pyspark", "mypy", "src/example.py"),
    ("pydata", "nbstripout", "analysis.ipynb"),
    ("airflow", "import", "dags/orders.py"),
])
def test_task_end_validator(tmp_path, stack, tool, path, monkeypatch):
    if tool == "import":
        if not importlib.util.find_spec("airflow"):
            pytest.skip("Install Airflow to exercise DagBag")
        monkeypatch.setenv("AIRFLOW_HOME", str(tmp_path / "home"))
    elif not shutil.which(tool):
        pytest.skip(f"Install {tool} to exercise its real diagnostics")
    pack = PACKS / f"uf-{stack}"
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        before = (root / path).read_bytes()
        result = validate(pack, f"{stack}-{tool}", root, path)
        assert result["verdict"] == want, result
        assert (root / path).read_bytes() == before
        if want == "fail" and tool == "mypy":
            assert "return-value" in result["reason"]
        if want == "fail" and tool == "import":
            assert "orders.py" in result["reason"]


def test_airflow_checks_nested_files_without_dag_keywords(tmp_path, monkeypatch):
    if not importlib.util.find_spec("airflow"):
        pytest.skip("Install Airflow to exercise DagBag")
    monkeypatch.setenv("AIRFLOW_HOME", str(tmp_path / "home"))
    pack = PACKS / "uf-airflow"
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    nested = root / "dags/jobs"
    nested.mkdir()
    (nested / "broken.py").write_text('raise RuntimeError("broken helper")')
    result = validate(pack, "airflow-import", root, "dags/jobs/broken.py")
    assert result["verdict"] == "fail" and "broken helper" in result["reason"]
