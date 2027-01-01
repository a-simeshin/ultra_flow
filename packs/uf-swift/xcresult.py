"""Pipe xcrun xcresulttool get test-results tests --path Run.xcresult here for JUnit XML."""

import json
import math
import sys
import xml.etree.ElementTree as ET


def cases(nodes, parents=()):
    for node in nodes:
        children = node.get("children", [])
        if node["nodeType"] == "Test Case":
            yield parents, node
        else:
            yield from cases(children, (*parents, node["name"]))


def convert(report):
    suite = ET.Element("testsuite", name="Xcode")
    for parents, node in cases(report["testNodes"]):
        duration = float(node.get("durationInSeconds", 0))
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("Invalid test duration")
        case = ET.SubElement(suite, "testcase", classname=".".join(parents),
                             name=node["name"], time=str(duration))
        result = node["result"]
        if result == "Failed":
            messages = [child["name"] for child in node.get("children", [])
                        if child["nodeType"] == "Failure Message"]
            tag = "error" if "System Failures" in parents else "failure"
            ET.SubElement(case, tag, message="\n".join(messages) or result)
        elif result in ("Skipped", "Expected Failure"):
            ET.SubElement(case, "skipped", message=result)
        elif result != "Passed":
            raise ValueError(f"Unknown test result: {result}")
    if not len(suite):
        raise ValueError("No test cases in xcresult")
    suite.set("tests", str(len(suite)))
    for attr, tag in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped")):
        suite.set(attr, str(len(suite.findall(f"testcase/{tag}"))))
    return suite


if __name__ == "__main__":
    try:
        ET.ElementTree(convert(json.load(sys.stdin))).write(sys.stdout.buffer, encoding="utf-8")
    except (ValueError, KeyError, TypeError) as exc:
        sys.exit(f"xcresult: {exc}")
