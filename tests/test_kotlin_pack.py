import os
import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
KOTLIN = PACKS / "uf-kotlin"
ANDROID = PACKS / "uf-android"
KTOR = PACKS / "uf-ktor"
SOURCE = "src/test/kotlin/ExampleTest.kt"


@pytest.mark.parametrize("pack,expected", [
    (KOTLIN, "uf-kotlin"), (ANDROID, "uf-kotlin, uf-android"), (KTOR, "uf-kotlin, uf-ktor"),
])
def test_detect_kotlin_packs(tmp_path, capsys, pack, expected):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for layer in (KOTLIN, ANDROID, KTOR):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    rules = {rule["id"]: rule["pattern"] for rule in load_rules(state)}
    assert rules["Thread.sleep"] == "Thread.sleep("
    assert rules["SystemClock.sleep"] == "SystemClock.sleep("
    assert rules["embeddedServer"] == "embeddedServer("


def require_gradle(pack):
    if not shutil.which("gradle"):
        pytest.skip("Install Gradle to exercise native JUnit reports")
    if pack == ANDROID:
        sdk = os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT")
        if not sdk or not (Path(sdk) / "platforms/android-36/android.jar").is_file():
            pytest.skip("Install Android SDK platform 36 and set ANDROID_HOME")


@pytest.mark.parametrize("pack", [KOTLIN, ANDROID, KTOR], ids=lambda p: p.name)
def test_doctor_checks_both_fixtures(tmp_path, capsys, pack):
    require_gradle(pack)
    # Resolve plugins and compiler dependencies before doctor's 60 second timeout.
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "warmup")
    subprocess.run(["gradle", "test"], cwd=root, check=True, timeout=300)
    pack = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("TEST-*.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing" / SOURCE, fixtures / "failing" / SOURCE)
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("pack,name,path,diagnostic", [
    (KOTLIN, "ktlint", SOURCE, "standard:comma-spacing"),
    (KOTLIN, "detekt", SOURCE, "EmptyCatchBlock"),
    (ANDROID, "android-lint", "src/main/res/layout/cart.xml", "HardcodedText"),
    (KTOR, "ktor-test", SOURCE, "ExampleTest"),
])
def test_task_end_validator(tmp_path, pack, name, path, diagnostic):
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    if name == "ktlint":
        if not shutil.which(name):
            pytest.skip("Install ktlint to exercise its real diagnostics")
    else:
        require_gradle(pack)
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", [path])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
