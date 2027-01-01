import json
import os
import sys

import pytest

from ultra_flow.principles.doctor import readiness


def doctor(root, capsys, code, settings='check.junit = "reports/*.xml"', expected=0):
    state = root / ".ultra_flow"
    state.mkdir()
    (state / "principles.toml").write_text("[principles.A1]\nenabled = false\n[principles.A6]\nenabled = false\n")
    command = json.dumps([sys.executable, "-c", code])
    (state / "config.toml").write_text(
        f'[[paths]]\nglob = "**"\nprofile = "software"\ncheck.fast = {command}\n{settings}\n'
    )
    assert readiness(root, True) == expected
    return next(row for row in json.loads(capsys.readouterr().out)["checks"] if row["id"] == "A5")


def test_fresh_reports(tmp_path, capsys):
    row = doctor(tmp_path, capsys, """
from pathlib import Path
Path("reports").mkdir()
Path("reports/a.xml").write_text('<testsuite><testcase name="a" time="1.25"/></testsuite>')
Path("reports/b.xml").write_text('<testsuite><testcase name="b" time="0.5"/><testcase name="c"><skipped/></testcase></testsuite>')
""")
    assert row["status"] == "ok"
    assert "2 executed" in row["detail"] and "1.75s" in row["detail"]


@pytest.mark.parametrize("stale", [False, True])
def test_requires_current_report(tmp_path, capsys, stale):
    if stale:
        report = tmp_path / "reports/old.xml"
        report.parent.mkdir()
        report.write_text("<testsuite/>")
        os.utime(report, (1, 1))
    row = doctor(tmp_path, capsys, "pass", expected=1)
    assert row["status"] == "fail" and "pytest --junitxml" in row["fix"]
    assert ("stale" if stale else "No JUnit report") in row["detail"]


def test_json_converter(tmp_path, capsys):
    data = {"schema_version": 1, "executed": 1, "failed": 0, "duration_s": 0.25,
            "tests": [{"id": "::a", "name": "a", "classname": "", "file": None, "duration_s": 0.25, "outcome": "passed"}]}
    converter = json.dumps([sys.executable, "-c", "print(open('result.json').read())"])
    row = doctor(tmp_path, capsys, f"open('result.json', 'w').write({json.dumps(data)!r})",
                 f'[check]\nresult_format = "json"\ncommand = {converter}')
    assert row["status"] == "ok" and "1 executed" in row["detail"] and "0.25s" in row["detail"]
