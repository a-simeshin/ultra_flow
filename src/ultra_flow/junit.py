"""Read JUnit reports and version 1 check converter output."""

import json
import math
import subprocess
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass
from glob import glob
from pathlib import Path
from typing import Literal

from ultra_flow.state import SCHEMA_VERSION

Paths = Iterable[str | Path] | str | Path


@dataclass(frozen=True)
class Test:
    id: str
    name: str
    classname: str
    file: str | None
    duration_s: float
    outcome: Literal["passed", "failed", "error", "skipped"]

    def __post_init__(self):
        if not all(isinstance(s, str) for s in (self.id, self.name, self.classname)) or not self.name.strip():
            raise ValueError("invalid test identity")
        if self.id != f"{self.classname.strip()}::{self.name.strip()}":
            raise ValueError(f"invalid test id: {self.id!r}")
        if self.file is not None and not isinstance(self.file, str):
            raise ValueError("invalid test file")
        if self.outcome not in ("passed", "failed", "error", "skipped"):
            raise ValueError(f"invalid outcome for {self.id}")
        if type(self.duration_s) not in (int, float) or not math.isfinite(self.duration_s) or self.duration_s < 0:
            raise ValueError(f"invalid duration for {self.id}")


@dataclass(frozen=True)
class Result:
    tests: list[Test]
    executed: int
    failed: int
    duration_s: float
    schema_version: int = SCHEMA_VERSION

    @property
    def skipped(self) -> int:
        return len(self.tests) - self.executed


def _result(tests: list[Test]) -> Result:
    return Result(tests, sum(t.outcome != "skipped" for t in tests),
                  sum(t.outcome in ("failed", "error") for t in tests), math.fsum(t.duration_s for t in tests))


class _ReportBuilder(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("DOCTYPE is not allowed in JUnit reports")


def _case(node: ET.Element) -> Test:
    name = node.get("name", "").strip()
    classname = node.get("classname", "").strip()
    tags = {child.tag for child in node}
    if "error" in tags:
        outcome = "error"
    elif "failure" in tags:
        outcome = "failed"
    elif "skipped" in tags:
        outcome = "skipped"
    else:
        outcome = "passed"
    return Test(f"{classname}::{name}", name, classname, node.get("file"), float(node.get("time", "0")), outcome)


def parse(paths: Paths, *, cwd: Path | None = None, since_ns: int | None = None) -> Result:
    """Read each matching report once, preserving input order and sorting glob matches."""
    tests = []
    seen = set()
    if isinstance(paths, (str, Path)):
        paths = [paths]
    for item in paths:
        pattern = (cwd or Path(".")) / item
        files = [pattern] if pattern.is_file() else sorted(map(Path, glob(str(pattern), recursive=True)))
        if not files:
            raise FileNotFoundError(f"No JUnit report matches {pattern}")
        for path in files:
            if path in seen:
                continue
            seen.add(path)
            if since_ns is not None and path.stat().st_mtime_ns < since_ns:
                raise ValueError(f"stale JUnit report: {path}")
            try:
                root = ET.parse(path, parser=ET.XMLParser(target=_ReportBuilder())).getroot()
                if root.tag not in ("testsuite", "testsuites"):
                    raise ValueError(f"unexpected root <{root.tag}>")
                tests.extend(_case(node) for node in root.iter("testcase"))
            except (ET.ParseError, ValueError, LookupError) as exc:
                raise ValueError(f"{path}: invalid JUnit XML: {exc}") from exc
    return _result(tests)


def parse_json(stdout: str) -> Result:
    """Check converter totals against the individual test records."""
    data = json.loads(stdout)
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != SCHEMA_VERSION:
        raise ValueError("unsupported check result schema_version")
    if not isinstance(data.get("tests"), list):
        raise TypeError("expected a list of tests")
    try:
        result = _result([Test(**row) for row in data["tests"]])
    except TypeError as exc:
        raise ValueError(f"invalid test record: {exc}") from exc
    for key in ("executed", "failed"):
        if type(data.get(key)) is not int or data[key] != getattr(result, key):
            raise ValueError(f"invalid check result {key}")
    duration = data.get("duration_s")
    if type(duration) not in (int, float) or not math.isclose(duration, result.duration_s):
        raise ValueError("invalid check result duration_s")
    return result


def parse_check(cfg: dict, paths: Paths = (), *, cwd: Path | None = None, since_ns: int | None = None) -> Result:
    """Use config.load() settings and run an explicitly configured converter in cwd."""
    fmt = cfg.get("check.result_format", ("junit",))[0]
    if fmt == "junit":
        return parse(paths, cwd=cwd, since_ns=since_ns)
    if fmt != "json":
        raise ValueError(f"unknown check.result_format: {fmt!r}")
    command = cfg.get("check.command", (None,))[0]
    if not isinstance(command, list) or not command or not all(isinstance(arg, str) for arg in command):
        raise ValueError("check.command must be a nonempty argument list")
    from ultra_flow.modules.protocol import python_argv

    return parse_json(subprocess.check_output(python_argv(command), cwd=cwd, encoding="utf-8", timeout=30))


def last_started(path: Path) -> str:
    """Keep start tags even when the watchdog interrupted the XML writer."""
    class LastCase(_ReportBuilder):
        last = ""

        def start(self, tag, attrs):
            if tag == "testcase" and attrs.get("name"):
                self.last = f"{attrs.get('classname', '')}::{attrs['name']}"
            return super().start(tag, attrs)

    target = LastCase()
    try:
        ET.parse(path, parser=ET.XMLParser(target=target))
    except (OSError, ET.ParseError, ValueError, LookupError):
        pass
    return target.last
