"""Run ArchUnit through the project's test lifecycle when directly declared."""

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def configured(build):
    if build.name == "pom.xml":
        dependencies = ET.parse(build).findall("./{*}dependencies/{*}dependency")
        return any(
            dep.findtext("{*}groupId", "").strip() == "com.tngtech.archunit"
            and dep.findtext("{*}artifactId", "").strip().startswith("archunit")
            for dep in dependencies
        )
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", build.read_text(encoding="utf-8"), flags=re.DOTALL)
    return "com.tngtech.archunit:archunit" in text


def validate(root):
    build = next((root / name for name in ("pom.xml", "build.gradle.kts", "build.gradle") if (root / name).is_file()), None)
    if not build or not configured(build):
        return "pass", "No direct ArchUnit dependency found. Confirm the test setup before proposing ArchUnit."
    maven = build.name == "pom.xml"
    mvn, gradle = ("mvnw.cmd", "gradlew.bat") if sys.platform == "win32" else ("mvnw", "gradlew")
    wrapper = root / (mvn if maven else gradle)
    if not wrapper.is_file():
        return "fail", f"Missing project wrapper: restore {wrapper.name}"
    args = ["-q", "test"] if maven else ["test"]
    result = subprocess.run([str(wrapper.resolve()), *args], cwd=root, capture_output=True, text=True, check=False)
    if result.returncode:
        return "fail", (result.stdout + result.stderr).strip()
    return "pass", ""


if __name__ == "__main__":
    try:
        verdict, reason = validate(Path(json.load(sys.stdin)["project"]))
    except (OSError, ValueError, ET.ParseError) as exc:
        verdict, reason = "fail", str(exc)
    print(json.dumps({"verdict": verdict, "reason": reason}))
