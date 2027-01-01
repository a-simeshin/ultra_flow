import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from ultra_flow import junit, modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
SWIFT = PACKS / "uf-swift"
SWIFTUI = PACKS / "uf-swiftui"
CONVERTER = [sys.executable, str(SWIFT / "xcresult.py")]


@pytest.mark.parametrize("pack,expected", [(SWIFT, "uf-swift"), (SWIFTUI, "uf-swift, uf-swiftui")])
def test_detect_swift_packs(tmp_path, capsys, pack, expected):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for layer in (SWIFT, SWIFTUI):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    assert {"Thread.sleep", "Task.sleep", "usleep"} <= {r["id"] for r in load_rules(state)}
    assert stacks.load(SWIFT)["grammar"]["package"] == "tree-sitter-swift"


@pytest.fixture(scope="module")
def swift_environment(tmp_path_factory):
    if not shutil.which("swift"):
        pytest.skip("Install Swift to exercise Swift Testing reports")
    with pytest.MonkeyPatch.context() as env:
        if sys.platform == "darwin":
            developer = subprocess.check_output(["xcode-select", "-p"], text=True).strip()
            if developer.endswith("/CommandLineTools"):
                # Standalone CLT 6.3 passes -I instead of -F for Testing.framework.
                frameworks = f"{developer}/Library/Developer/Frameworks"
                env.setenv("ADDITIONAL_SWIFT_DRIVER_FLAGS", (
                    f"-F{frameworks} -Xlinker -rpath -Xlinker {frameworks} "
                    f"-Xlinker -rpath -Xlinker {developer}/Library/Developer/usr/lib"
                ))
                env.setenv("DYLD_FRAMEWORK_PATH", f"{developer}/usr/lib")
            if "SWIFTPM_TESTS_MODULECACHE" not in os.environ:
                # A cold Apple SDK build can exceed doctor's per-check timeout.
                root = tmp_path_factory.mktemp("swift")
                env.setenv("SWIFTPM_TESTS_MODULECACHE", str(root / "modules"))
                project = shutil.copytree(SWIFTUI / "fixtures/passing", root / "warmup")
                subprocess.run(["swift", "build", "--build-tests"], cwd=project, check=True)
        yield


@pytest.mark.usefixtures("swift_environment")
@pytest.mark.parametrize("pack,source", [(SWIFT, "Counter.swift"), (SWIFTUI, "ContentView.swift")])
def test_doctor_checks_both_fixtures(tmp_path, capsys, pack, source):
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
    (SWIFT, "swift-format", "Counter.swift", "Spacing"),
    (SWIFT, "swiftlint", "Counter.swift", "force_cast"),
    (SWIFTUI, "swiftui-state", "ContentView.swift", "private_swiftui_state"),
])
def test_task_end_validator(tmp_path, pack, name, path, diagnostic):
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    tool = "swift" if name == "swift-format" else "swiftlint"
    if not shutil.which(tool):
        pytest.skip(f"Install {tool} to exercise its real diagnostics")
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", [path])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]


def test_recorded_xcresult(tmp_path):
    recording = (SWIFT / "fixtures/xcresult.json").read_bytes()
    report = tmp_path / "junit.xml"
    report.write_bytes(subprocess.check_output(CONVERTER, input=recording))
    result = junit.parse(report)
    assert result.executed == result.failed == 1
    assert result.tests[0].outcome == "error"
    assert result.tests[0].classname == "mdoc.mdocUITests.System Failures"
    assert "runner crashed" in ET.parse(report).find("testcase/error").get("message")


def test_xcresult_outcomes(tmp_path):
    cases = [{"nodeType": "Test Case", "result": result, "name": f"test{index}", "durationInSeconds": 0.25}
             for index, result in enumerate(("Passed", "Failed", "Skipped", "Expected Failure"))]
    cases[1]["children"] = [{"nodeType": "Failure Message", "name": "a < b & c"}]
    data = {"testNodes": [{"nodeType": "Test Suite", "name": "Example", "children": cases}]}
    report = tmp_path / "junit.xml"
    report.write_bytes(subprocess.check_output(CONVERTER, input=json.dumps(data).encode()))
    result = junit.parse(report)
    assert (result.executed, result.failed, result.skipped, result.duration_s) == (2, 1, 2, 1)
    assert ET.parse(report).find("testcase/failure").get("message") == "a < b & c"


@pytest.mark.parametrize("nodes", [[], [{"nodeType": "Test Case", "name": "test", "result": "Unknown"}]])
def test_xcresult_rejects_incomplete_results(nodes):
    result = subprocess.run(CONVERTER, check=False, input=json.dumps({"testNodes": nodes}), capture_output=True, text=True)
    assert result.returncode and not result.stdout
