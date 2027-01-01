import shutil
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACK = Path(__file__).resolve().parents[1] / "packs/uf-python"


def test_detect_python_pack(tmp_path, capsys):
    root = shutil.copytree(PACK / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    assert main(["-C", str(root), "pack", "add", str(PACK)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == ".: uf-python"
    source = "unittest.mock.MagicMock(); patch('x'); print(caplog); obj._internal; time.sleep(1)"
    hits = find("test_example.py", source, [1], load_rules(state))
    assert [hit.text for hit in hits] == [
        "unittest.mock", "MagicMock", "patch(", "print(", "caplog", "._internal", "time.sleep"
    ]
    assert not find("test_example.py", "printer = print; obj.public; dispatch()", [1], load_rules(state))


def test_doctor_checks_both_fixtures(tmp_path, capsys):
    pack = shutil.copytree(PACK, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("junit.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing/src/example.py", fixtures / "failing/src/example.py")
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("name,diagnostic", [("ruff", "S602"), ("ty", "invalid-explicit-return"), ("bandit", "B602")])
def test_task_end_validator(tmp_path, name, diagnostic):
    assert name in stacks.load(PACK)["validators"]
    module = modules.load(PACK / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    if not shutil.which(name):
        pytest.skip(f"Install {name} to exercise its real diagnostics")
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(PACK / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", ["src/example.py"])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
