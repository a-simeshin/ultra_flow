"""Run declared project commands and retain their combined output."""

import math
import os
import re
import signal
import subprocess
import time
from pathlib import Path
from typing import NamedTuple

from ultra_flow import config, junit
from ultra_flow.principles import config as principles
from ultra_flow.project import Project


class CommandResult(NamedTuple):
    exit_code: int
    duration: float
    log_path: Path
    detail: str = ""
    rejected: bool = False


def _status(root: Path) -> set[str]:
    output = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all", "--no-renames"],
        cwd=root, encoding="utf-8", stderr=subprocess.PIPE, timeout=30)
    return set(output.splitlines())


def _kill_group(process):
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, timeout=10, check=True)
        except (OSError, subprocess.SubprocessError):
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def _execute(root, cmd, timeout, stream):
    group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    # ponytail: a string is a shell line; a list runs without a shell
    with subprocess.Popen(cmd, shell=isinstance(cmd, str), cwd=root, env=dict(os.environ, PYTHONUTF8="1"),
                          stdout=stream, stderr=subprocess.STDOUT, **group) as process:
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(process)
            raise


def _last_test(log: Path, report: Path, started: int) -> str:
    if report.is_file() and report.stat().st_mtime_ns >= started:
        case = junit.last_started(report)
        if case:
            return case
    last = ""
    with log.open(encoding="utf-8", errors="replace") as output:
        for line in output:
            if re.search(r"::\S+|\btest[_A-Z]\w*|^=== RUN |^test \S+|\b\w+Test\b", line):
                last = line.strip()
    return last


def command_timeout(state: Path):
    return config.load(state).get("tests.command_timeout_s", (900,))[0]


def run_project_command(project: Project, name: str, cmd: list[str] | str, timeout: float | None = None,
                        *, check_tree: bool = True) -> CommandResult:
    settings = principles.read(project.state)
    if timeout is None:
        timeout = settings.get("tests", {}).get("command_timeout_s")
    if timeout is None:
        timeout = command_timeout(project.state)
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise config.ConfigError("command timeout must be a positive number of seconds")
    entry = settings.get("principles", {}).get("T10", {})
    mode = entry.get("mode", "block") if entry.get("enabled", True) else "off"
    check_tree = check_tree and mode != "off" and (project.root / ".git").exists()
    directory = project.state / "runs/commands"
    directory.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-zA-Z0-9_.-]", "_", name)
    log = directory / f"{time.time_ns()}-{name}.log"
    start = time.perf_counter()  # monotonic() ticks every ~15.6 ms on Windows 3.12, so a fast command took 0.0 s
    detail = ""
    rejected = False
    with log.open("wb") as stream:
        try:
            if not cmd:
                raise ValueError("empty command")
            before = _status(project.root) if check_tree else set()
            started = time.time_ns()
            try:
                code = _execute(project.root, cmd, timeout, stream)
            except subprocess.TimeoutExpired:
                code = 124
                rejected = True
                last = _last_test(log, project.root / "junit.xml", started)
                detail = f"build: FAILED (timeout after {timeout:g} s)"
                if last:
                    detail += f", last test: {last}"
                stream.write(b"\nCommand timed out")
            if check_tree and (added := _status(project.root) - before):
                if mode != "warn":
                    code = code or 1
                    rejected = True
                prefix = "build: FAILED" if mode != "warn" else "warning"
                paths = ", ".join(sorted(line[3:] for line in added))
                detail += ("\n" if detail else "") + f"{prefix} (T10: {paths})"
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            detail = f"build: FAILED ({exc})"
            code = 127
            rejected = True
        if detail:
            stream.write(f"\n{detail}\n".encode())
    return CommandResult(code, time.perf_counter() - start, log, detail, rejected)
