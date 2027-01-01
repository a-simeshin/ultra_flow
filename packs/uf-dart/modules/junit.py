"""Pipe dart test --reporter json into this script for XML, or use --uf with a report file."""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import asdict
from pathlib import Path


def convert(lines):
    suites, cases, outcomes, errors = {}, {}, {}, {}
    complete = False
    for line in lines:
        event = json.loads(line)
        kind = event["type"]
        if kind == "suite":
            suite = event["suite"]
            # Flutter emits absolute paths. Keep case ids stable across checkouts.
            path = Path(suite["path"] or f"suite-{suite['id']}")
            if path.is_relative_to(Path.cwd()):
                path = path.relative_to(Path.cwd())
            suites[suite["id"]] = path.as_posix()
        elif kind == "testStart":
            test = event["test"]
            path = suites[test["suiteID"]]
            cases[test["id"]] = (event["time"], ET.Element(
                "testcase", classname=path, file=path, name=test["name"]
            ))
        elif kind == "error":
            key = event["testID"]
            errors.setdefault(key, []).append(event["error"] + "\n" + event.get("stackTrace", ""))
            # A late asynchronous error gets no second testDone, even for a hidden test.
            if key in outcomes:
                outcomes[key] = "failure" if event["isFailure"] else "error"
        elif kind == "testDone":
            key = event["testID"]
            start, case = cases[key]
            case.set("time", str((event["time"] - start) / 1000))
            if event["result"] not in ("success", "failure", "error"):
                raise ValueError("Invalid Dart test result")
            outcomes[key] = event["result"]
            if event["hidden"]:
                outcomes[key] = "hidden"
            elif event["skipped"]:
                outcomes[key] = "skipped"
        elif kind == "done":
            complete = event["success"] is not None

    if not complete or cases.keys() != outcomes.keys():
        raise ValueError("Incomplete Dart test report")
    root = ET.Element("testsuite", name="dart")
    for key, (_, case) in cases.items():
        outcome = outcomes[key]
        if outcome == "hidden":
            continue
        if outcome != "success":
            ET.SubElement(case, outcome).text = "\n".join(errors.get(key, []))
        root.append(case)
    root.set("tests", str(len(root)))
    for tag in ("failure", "error", "skipped"):
        root.set(tag if tag == "skipped" else tag + "s", str(len(root.findall(f"testcase/{tag}"))))
    # XML 1.0 excludes control characters such as ANSI escape prefixes.
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", ET.tostring(root, encoding="unicode"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uf", action="store_true", help="write junit.xml and print the uf check result")
    parser.add_argument("report", nargs="?", type=argparse.FileType("r", encoding="utf-8"), default=sys.stdin)
    args = parser.parse_args()
    xml = convert(args.report)
    if args.uf:
        from ultra_flow import junit

        path = Path("junit.xml")
        path.write_text(xml, encoding="utf-8")
        print(json.dumps(asdict(junit.parse(path))))
    else:
        # Bytes, so Windows text mode neither adds CR nor picks a code page.
        sys.stdout.buffer.write(xml.encode() + b"\n")
