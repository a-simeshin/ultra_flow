import importlib.util
import shutil
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
TOKENS = {
    "uf-fastapi": "app.router.routes.append(",
    "uf-flask": "app.view_functions.update(",
    "uf-django": "client.force_login(",
}


@pytest.fixture(params=TOKENS)
def pack(request):
    return PACKS / request.param


def test_detect_framework(pack, tmp_path, capsys):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for name in ("uf-python", *TOKENS):
        assert main(["-C", str(root), "pack", "add", str(PACKS / name)]) == 0
    capsys.readouterr()
    stack = stacks.load(PACKS / "uf-python", pack)
    assert set(stack["validators"]) <= modules.discover(state).keys()
    assert stack["commands"]["lint"][:2] == ["ruff", "check"]
    assert stack["commands"]["typecheck"] == ["mypy", "."]
    assert stack["grammar"]["package"] == "tree-sitter-python"
    token = TOKENS[pack.name]
    rules = load_rules(state)
    assert [hit.text for hit in find("test_api.py", token + "user)", [1], rules)] == [token]
    assert not find("test_api.py", f'"{token}"  # {token}', [1], rules)

    def detect():
        assert main(["-C", str(root), "stack", "detect"]) == 0
        return capsys.readouterr().out.strip()

    expected = f".: uf-python, {pack.name}"
    assert detect() == expected
    if pack.name == "uf-django":
        (root / "manage.py").unlink()
        assert detect() == expected
        (root / "manage.py").touch()
    (root / "pyproject.toml").write_text("")
    assert detect() == (expected if pack.name == "uf-django" else ".: uf-python")


def test_doctor_checks_both_fixtures(pack, tmp_path, capsys):
    copy = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(copy)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(copy.rglob("junit.xml"))
    fixtures = copy / "fixtures"
    shutil.copyfile(fixtures / "passing/src/example.py", fixtures / "failing/src/example.py")
    assert main(["doctor", "--stack", str(copy)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


def test_task_end_validator(pack, tmp_path):
    name = pack.name.removeprefix("uf-") + "-mypy"
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    if not shutil.which("mypy") or (pack.name == "uf-django" and not importlib.util.find_spec("mypy_django_plugin")):
        pytest.skip("Install mypy and django-stubs to exercise their real diagnostics")
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", ["src/example.py"])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert "dict-item" in result["reason"]
