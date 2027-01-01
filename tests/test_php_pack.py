import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
PHP = PACKS / "uf-php"
LARAVEL = PACKS / "uf-laravel"
SYMFONY = PACKS / "uf-symfony"


@pytest.mark.parametrize("pack,expected", [
    (PHP, "uf-php"), (LARAVEL, "uf-php, uf-laravel"), (SYMFONY, "uf-php, uf-symfony"),
])
def test_detect_php_packs(tmp_path, capsys, pack, expected):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for layer in (PHP, LARAVEL, SYMFONY):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    rules = {rule["id"]: rule["pattern"] for rule in load_rules(state)}
    assert rules["PHPUnit.createMock"] == "createMock("
    assert rules["laravel.actingAs"] == "actingAs("
    assert rules["symfony.loginUser"] == "loginUser("


@pytest.mark.parametrize("pack,source", [
    (PHP, "src/Example.php"), (LARAVEL, "app/Example.php"), (SYMFONY, "src/Example.php"),
])
def test_doctor_checks_both_fixtures(tmp_path, capsys, pack, source):
    if not shutil.which("phpunit"):
        pytest.skip("Install PHPUnit to exercise JUnit reports")
    pack = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("junit.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing" / source, fixtures / "failing" / source)
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("pack,name,path,diagnostic", [
    (PHP, "phpstan", "src/Example.php", "should return int"),
    (LARAVEL, "pint", "app/Example.php", "Example.php"),
    (SYMFONY, "php-cs-fixer", "src/Example.php", "Example.php"),
    (SYMFONY, "psalm", "src/Example.php", "InvalidReturnType"),
])
def test_task_end_validator(tmp_path, pack, name, path, diagnostic):
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    if not shutil.which(name) or (name == "psalm" and not shutil.which("composer")):
        pytest.skip(f"Install {name} and its prerequisites to exercise real diagnostics")
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        if name == "psalm":
            subprocess.run(["composer", "dump-autoload"], cwd=root, check=True)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", [path])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
