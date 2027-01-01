import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
CSHARP = PACKS / "uf-csharp"
ASPNETCORE = PACKS / "uf-aspnetcore"


@pytest.mark.parametrize("pack,expected", [(CSHARP, "uf-csharp"), (ASPNETCORE, "uf-csharp, uf-aspnetcore")])
def test_detect_csharp_packs(tmp_path, capsys, pack, expected):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for layer in (CSHARP, ASPNETCORE):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    patterns = {rule["pattern"] for rule in load_rules(state)}
    assert {"Thread.Sleep", "Task.Delay", "UseInMemoryDatabase("} <= patterns


@pytest.fixture(scope="module")
def dotnet():
    if not shutil.which("dotnet"):
        pytest.skip("Install the .NET SDK to exercise the fixtures")
    sdks = subprocess.check_output(["dotnet", "--list-sdks"], text=True)
    runtimes = subprocess.check_output(["dotnet", "--list-runtimes"], text=True)
    supported = any(int(line.split(".")[0]) >= 10 for line in sdks.splitlines())
    if not supported or "Microsoft.AspNetCore.App 10." not in runtimes:
        pytest.skip("Install the .NET 10 SDK and ASP.NET Core runtime to exercise the fixtures")


@pytest.mark.parametrize("pack,source", [(CSHARP, "ConversionTests.cs"), (ASPNETCORE, "HeaderTests.cs")])
def test_doctor_checks_both_fixtures(tmp_path, capsys, pack, source, dotnet):
    pack = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("TestResults"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing" / source, fixtures / "failing" / source)
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("pack,name,path,diagnostic", [
    (CSHARP, "roslyn", "ConversionTests.cs", "CA2021"),
    (ASPNETCORE, "aspnetcore-analyzers", "HeaderTests.cs", "ASP0019"),
])
def test_task_end_validator(tmp_path, pack, name, path, diagnostic, dotnet):
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", [path])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
