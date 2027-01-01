import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from ultra_flow import config, junit

REPORTS = Path(__file__).parent / "fixtures" / "junit"


@pytest.mark.parametrize(("producer", "executed", "failed", "skipped", "durations", "outcomes"), [
    ("pytest", 2, 1, 1, [0.010, 0.020, 0.001], ["passed", "failed", "skipped"]),
    ("surefire", 2, 1, 0, [0.1, 0.4], ["passed", "error"]),
    ("gradle", 1, 0, 1, [0.032, 0], ["passed", "skipped"]),
    ("go-junit-report", 2, 1, 0, [0.01, 0.03], ["passed", "failed"]),
    ("jest-junit", 1, 0, 1, [0.005, 0], ["passed", "skipped"]),
    ("nextest", 2, 0, 0, [0.012345, 0.06], ["passed", "passed"]),
])
def test_producer(producer, executed, failed, skipped, durations, outcomes):
    result = junit.parse([REPORTS / f"{producer}.xml"])
    assert (result.executed, result.failed, result.skipped) == (executed, failed, skipped)
    assert result.duration_s == pytest.approx(sum(durations))
    assert [t.duration_s for t in result.tests] == durations
    assert [t.outcome for t in result.tests] == outcomes


def test_overlapping_files_and_globs():
    result = junit.parse([REPORTS / "pytest.xml", str(REPORTS / "*.xml")])
    assert (result.executed, result.failed, result.skipped) == (10, 3, 3)
    assert result.tests[0].id == "tests.test_cart::test_add[2]"
    assert result.tests[0].file is None
    assert next(t for t in result.tests if t.name == "basket loads").file == "basket.test.js"


def test_nested_suites_and_stable_id(tmp_path):
    report = tmp_path / "run[1].xml"
    report.write_text('<testsuite><testsuite><testcase classname=" cart " name=" add " file="a"/></testsuite></testsuite>')
    first = junit.parse(report)
    assert first.executed == 1
    assert first.tests[0].duration_s == 0
    report.write_text('<testsuite><testcase classname="cart" name="add" time="1" file="b"/></testsuite>')
    assert first.tests[0].id == junit.parse(report).tests[0].id == "cart::add"


@pytest.mark.parametrize("xml", [
    "<testsuite>",
    "<other/>",
    '<testsuite><testcase name="test" time="NaN"/></testsuite>',
    '<!DOCTYPE testsuite [<!ENTITY x "test">]><testsuite><testcase name="&x;"/></testsuite>',
])
def test_bad_report_names_file(tmp_path, xml):
    report = tmp_path / "broken.xml"
    report.write_text(xml)
    with pytest.raises(ValueError, match=r"broken\.xml: invalid JUnit XML"):
        junit.parse([REPORTS / "pytest.xml", report])


def test_missing_report(tmp_path):
    with pytest.raises(FileNotFoundError, match="missing"):
        junit.parse(tmp_path / "missing*.xml")


def test_configured_converter(tmp_path):
    state = tmp_path / ".ultra_flow"
    state.mkdir()
    expected = junit.parse_check({}, "pytest.xml", cwd=REPORTS)
    data = asdict(expected)
    assert data["schema_version"] == 1
    (tmp_path / "result.json").write_text(json.dumps(data))
    command = [sys.executable, "-c", "print(open('result.json').read())"]
    (state / "config.toml").write_text(f'[check]\nresult_format = "json"\ncommand = {json.dumps(command)}\n')
    assert junit.parse_check(config.load(state, project_only=True), cwd=tmp_path) == expected


@pytest.mark.parametrize("override", [
    {"schema_version": 2}, {"executed": 0}, {"failed": 0}, {"duration_s": 0}, {"tests": [{}]},
])
def test_invalid_converter_result(override):
    data = asdict(junit.parse(REPORTS / "pytest.xml"))
    with pytest.raises(ValueError):
        junit.parse_json(json.dumps(data | override))


def test_unknown_format():
    with pytest.raises(ValueError, match="check.result_format"):
        junit.parse_check({"check.result_format": ("yaml", "project")})


def test_converter_requires_stable_ids():
    data = asdict(junit.parse(REPORTS / "pytest.xml"))
    data["tests"][0]["id"] = "run-123"
    with pytest.raises(ValueError, match="invalid test id"):
        junit.parse_json(json.dumps(data))
