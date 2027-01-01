import shutil
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACK = Path(__file__).resolve().parents[1] / "packs/uf-go"


def test_detect_go_pack(tmp_path, capsys):
    root = shutil.copytree(PACK / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    assert main(["-C", str(root), "pack", "add", str(PACK)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == ".: uf-go"
    source = 'package example\nfunc test() { time.Sleep(1) }'
    hits = find("example_test.go", source, [2], load_rules(state))
    assert [hit.text for hit in hits] == ["time.Sleep"]
    assert not find("example_test.go", 'var s = "time.Sleep" // time.Sleep(1)', [1], load_rules(state))


@pytest.mark.skipif(not shutil.which("go") or not shutil.which("gotestsum"), reason="Requires Go and gotestsum")
def test_doctor_checks_both_fixtures(tmp_path, capsys):
    pack = shutil.copytree(PACK, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("junit.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing/example.go", fixtures / "failing/example.go")
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("name,diagnostic", [
    ("go-vet", "self-assignment"), ("golangci-lint", "self-assignment"), ("staticcheck", "SA4018"),
])
def test_task_end_validator(tmp_path, name, diagnostic):
    assert name in stacks.load(PACK)["validators"]
    module = modules.load(PACK / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    if not shutil.which("go") or not shutil.which(module.command[2]):
        pytest.skip(f"Install {name} to exercise its real diagnostics")
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(PACK / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", ["example.go"])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]


def test_audit_validator():
    assert "govulncheck" in stacks.load(PACK)["validators"]
    module = modules.load(PACK / "modules/govulncheck/module.toml")
    assert module.events == ("task_end",)
    assert module.command[2:] == ("govulncheck", "./...")
