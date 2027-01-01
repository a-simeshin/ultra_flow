import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import load_rules
from ultra_flow.stacks import detect

PACK = Path(__file__).resolve().parents[1] / "packs/uf-shell"


@pytest.mark.parametrize("marker", [".shellcheckrc", "PSScriptAnalyzerSettings.psd1"])
def test_detect_shell_pack(tmp_path, capsys, marker):
    root = shutil.copytree(PACK / "fixtures/passing", tmp_path / "project")
    (root / ".shellcheckrc").unlink()
    (root / marker).touch()
    state = root / ".ultra_flow"
    state.mkdir()
    assert main(["-C", str(root), "pack", "add", str(PACK)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == ".: uf-shell"
    assert {rule["pattern"] for rule in load_rules(state) if rule["group"] == "sleep"} == {"sleep", "Start-Sleep"}


def require_module(name):
    if not shutil.which("pwsh") or subprocess.run(
        ["pwsh", "-NoProfile", "-Command", f"Import-Module {name} -ErrorAction Stop"], check=False
    ).returncode:
        pytest.skip(f"Install PowerShell and {name} to exercise its real diagnostics")


@pytest.mark.parametrize("source", ["src/example.sh", "src/Example.ps1"])
def test_doctor_checks_both_fixtures(tmp_path, capsys, monkeypatch, source):
    if source.endswith(".ps1"):
        require_module("Pester -MinimumVersion 5.0")
        monkeypatch.setattr(detect, "native_commands", lambda c: stacks.merge(c, c["windows"], commands=True))
    else:
        if not shutil.which("bats"):
            pytest.skip("Install Bats to exercise JUnit reports")
        monkeypatch.setattr(detect, "native_commands", lambda c: c)
    pack = shutil.copytree(PACK, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("*.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing" / source, fixtures / "failing" / source)
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("name,source,diagnostic", [
    ("shellcheck", "src/example.sh", "SC2086"),
    ("shfmt", "src/example.sh", "echo"),
    ("psscriptanalyzer", "src/Example.ps1", "PSAvoidUsingWriteHost"),
])
def test_task_end_validator(tmp_path, name, source, diagnostic):
    assert name in stacks.load(PACK)["validators"]
    module = modules.load(PACK / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    if name == "psscriptanalyzer":
        require_module("PSScriptAnalyzer")
    elif not shutil.which(name):
        pytest.skip(f"Install {name} to exercise its real diagnostics")
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(PACK / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", [source])
        result = protocol.call(module, request, root, strict=True, timeout=60)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
