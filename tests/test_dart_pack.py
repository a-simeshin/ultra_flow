import json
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
DART = PACKS / "uf-dart"
FLUTTER = PACKS / "uf-flutter"
CONVERTER = DART / "modules/junit.py"
# Dart 3.14.4, test 1.34.0, dart test --reporter json. Only the checkout prefix was normalized.
REPORT = DART / "fixtures/reporter.jsonl"


def install(root):
    (root / ".ultra_flow").mkdir()
    for layer in (DART, FLUTTER):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0


@pytest.mark.parametrize("pack,expected", [(DART, "uf-dart"), (FLUTTER, "uf-dart, uf-flutter")])
def test_detect_dart_packs(tmp_path, capsys, pack, expected):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    install(root)
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    rules = {rule["id"]: rule["pattern"] for rule in load_rules(root / ".ultra_flow")}
    assert rules["Future.delayed"] == "Future.delayed("
    assert rules["setMockMethodCallHandler"] == "setMockMethodCallHandler("


def test_recorded_report(tmp_path):
    xml = subprocess.check_output([sys.executable, CONVERTER], input=REPORT.read_bytes())
    suite = ET.fromstring(xml)
    assert suite.attrib == {"name": "dart", "tests": "4", "failures": "1", "errors": "1", "skipped": "1"}
    assert "Expected: <5>" in suite.findtext("testcase/failure")
    assert "a & b" in suite.findtext("testcase/error")
    install(tmp_path)
    shutil.copyfile(REPORT, tmp_path / "dart-tests.jsonl")
    command = stacks.load(DART, FLUTTER)["commands"]["converter"]
    result = junit.parse_json(subprocess.check_output(protocol.python_argv(command), cwd=tmp_path, text=True))
    assert (tmp_path / "junit.xml").read_text().strip() == xml.decode().strip()
    assert result == junit.parse(tmp_path / "junit.xml")
    assert (result.executed, result.failed, result.skipped) == (3, 2, 1)
    assert [test.outcome for test in result.tests] == ["passed", "skipped", "failed", "error"]
    assert result.tests[0].id == "test/example_test.dart::passes"
    assert result.tests[0].duration_s == 0.009


def test_late_error_and_incomplete_report():
    lines = REPORT.read_text().splitlines()
    error = json.dumps({"type": "error", "testID": 1, "error": "late", "isFailure": False})
    command = [sys.executable, CONVERTER]
    xml = subprocess.check_output(command, input="\n".join([*lines[:-1], error, lines[-1]]), text=True)
    assert ET.fromstring(xml).findtext("testcase/error").strip() == "late"
    result = subprocess.run(command, check=False, input="\n".join(lines[:-1]), capture_output=True, text=True)
    assert result.returncode and "Incomplete Dart test report" in result.stderr


@pytest.fixture(params=[DART, FLUTTER], ids=lambda p: p.name)
def pack(request):
    tool = request.param.name.removeprefix("uf-")
    if not shutil.which(tool):
        pytest.skip(f"Install {tool} to exercise native checks")
    return request.param


def test_doctor_checks_both_fixtures(tmp_path, capsys, pack):
    pack = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("dart-tests.jsonl"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing/lib/example.dart", fixtures / "failing/lib/example.dart")
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


def test_task_end_validator(tmp_path, pack):
    name, = stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        subprocess.run(stacks.load(pack)["commands"]["bootstrap"], cwd=root, check=True, timeout=120)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", ["lib/example.dart"])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert "unused_local_variable" in result["reason"]
