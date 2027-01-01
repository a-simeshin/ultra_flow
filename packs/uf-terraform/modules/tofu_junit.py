"""Run OpenTofu tests and translate JSON run events into JUnit XML."""

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

report = Path("junit.xml")
report.unlink(missing_ok=True)
result = subprocess.run(["tofu", "test", "-json", *sys.argv[1:]], stdout=subprocess.PIPE, check=False)
suite = ET.Element("testsuite", name="OpenTofu")
summary = None
for line in result.stdout.splitlines():
    event = json.loads(line)
    if event["type"] == "test_run":
        run = event["test_run"]
        case = ET.SubElement(suite, "testcase", classname=run["path"], name=run["run"])
        if run["status"] != "pass":
            ET.SubElement(case, {"fail": "failure", "skip": "skipped"}.get(run["status"], "error"))
    elif event["type"] == "test_summary":
        summary = event["test_summary"]
    elif event["type"] == "diagnostic":
        print(event["@message"], event["diagnostic"].get("detail", ""), file=sys.stderr)

if not summary or not len(suite) or len(suite) != sum(summary[k] for k in ("passed", "failed", "errored", "skipped")):
    sys.exit("Expected a complete OpenTofu test report with at least one run")
ET.ElementTree(suite).write(report, encoding="utf-8", xml_declaration=True)
sys.exit(result.returncode)
