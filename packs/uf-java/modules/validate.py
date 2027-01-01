"""Inspect direct plugin declarations and run Java task checks through the local wrapper."""

import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

MAVEN = {
    "spotless": ("spotless-maven-plugin", "spotless:check"),
    "pmd": ("maven-pmd-plugin", "pmd:check"),
    "checkstyle": ("maven-checkstyle-plugin", "checkstyle:check"),
    "spotbugs": ("spotbugs-maven-plugin", "spotbugs:check"),
    "jacoco": ("jacoco-maven-plugin", "verify"),
    "ossindex": ("ossindex-maven-plugin", "ossindex:audit"),
}
GRADLE = {
    "spotless": ("com.diffplug.spotless", "spotlessCheck"),
    "pmd": ("pmd", "pmdMain pmdTest"),
    "checkstyle": ("checkstyle", "checkstyleMain checkstyleTest"),
    "spotbugs": ("com.github.spotbugs", "spotbugsMain spotbugsTest"),
    "errorprone": ("net.ltgt.errorprone", "testClasses"),
    "jacoco": ("jacoco", "test jacocoTestCoverageVerification"),
    "ossindex": ("org.sonatype.gradle.plugins.scan", "ossIndexAudit"),
}


def maven():
    pom = ET.parse("pom.xml")
    plugins = pom.findall("./{*}build/{*}plugins/{*}plugin")
    ids = {p.findtext("{*}artifactId", "").strip() for p in plugins}
    checks = {name: goal for name, (plugin, goal) in MAVEN.items() if plugin in ids}
    # A report-only JaCoCo execution never enforces a coverage limit.
    if "jacoco" in checks and not any(
        goal.text and goal.text.strip() == "check"
        for plugin in plugins if plugin.findtext("{*}artifactId", "").strip() == "jacoco-maven-plugin"
        for goal in plugin.findall("./{*}executions/{*}execution/{*}goals/{*}goal")
    ):
        del checks["jacoco"]
    if any("ErrorProne" in (arg.text or "") for p in plugins for arg in p.iterfind(".//{*}arg")):
        checks["errorprone"] = "test-compile"
    if any(d.text and d.text.startswith("archunit") for d in pom.findall("./{*}dependencies/{*}dependency/{*}artifactId")):
        checks["archunit"] = "test"
    return checks


def gradle():
    build = Path("build.gradle.kts")
    if not build.exists():
        build = Path("build.gradle")
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", build.read_text(encoding="utf-8"), flags=re.DOTALL)
    ids = set()
    for block in re.findall(r"\bplugins\s*\{([^}]*)}", text):
        for line in re.split(r"[;\n]", block):
            if not re.search(r"\bapply\s*\(?\s*false", line):
                ids.update(re.findall(r"""^\s*(?:id\s*\(?\s*["'])?([\w.-]+)""", line))
    ids.update(re.findall(r"""\bapply\s*\(?\s*plugin\s*[:=]\s*["']([\w.-]+)""", text))
    checks = {name: task for name, (plugin, task) in GRADLE.items() if plugin in ids}
    if "com.tngtech.archunit:" in text:
        checks["archunit"] = "test"
    return checks


def detect():
    mvn, grad = ("mvnw.cmd", "gradlew.bat") if os.name == "nt" else ("mvnw", "gradlew")

    def run(name):  # cmd.exe does not run "./mvnw.cmd": Windows gets the absolute path
        return str(Path(name).resolve()) if os.name == "nt" else f"./{name}"

    if Path(mvn).is_file():
        return [run(mvn), "-q"], {"maven-compile": "test-compile", **maven()}
    if Path(grad).is_file():
        return [run(grad)], {"maven-compile": "testClasses", **gradle()}
    raise ValueError(f"Missing project wrapper: restore {mvn} or {grad}")


def validate(name):
    wrapper, checks = detect()
    if name not in checks:
        return "pass", f"No configured {name} check found. Propose it for approval before enabling it."
    result = subprocess.run([*wrapper, *checks[name].split()], capture_output=True, text=True, check=False)
    if result.returncode:
        return "fail", (result.stdout + result.stderr).strip()
    return "pass", ""


if __name__ == "__main__":
    if sys.argv[1:] == ["--detect"]:
        wrapper, checks = detect()
        print(json.dumps({key: [*wrapper, *args.split()] for key, args in checks.items()}))
    else:
        try:
            verdict, reason = validate(json.load(sys.stdin)["module"])
        except (OSError, ValueError, ET.ParseError) as exc:
            verdict, reason = "fail", str(exc)
        print(json.dumps({"verdict": verdict, "reason": reason}))
