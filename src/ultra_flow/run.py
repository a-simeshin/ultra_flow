"""Run declared project commands and retain their combined output."""

import os
import re
import subprocess
import time
from pathlib import Path
from typing import NamedTuple

from ultra_flow.project import Project


class CommandResult(NamedTuple):
    exit_code: int
    duration: float
    log_path: Path


def run_project_command(project: Project, name: str, cmd: list[str] | str, timeout: float) -> CommandResult:
    directory = project.state / "runs/commands"
    directory.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-zA-Z0-9_.-]", "_", name)
    log = directory / f"{time.time_ns()}-{name}.log"
    start = time.perf_counter()  # monotonic() ticks every ~15.6 ms on Windows 3.12, so a fast command took 0.0 s
    with log.open("wb") as stream:
        try:
            shell = isinstance(cmd, str)  # ponytail: a string is a shell line; a list runs without a shell
            if not cmd:
                raise ValueError("empty command")
            result = subprocess.run(cmd, check=False, shell=shell, cwd=project.root, env=dict(os.environ, PYTHONUTF8="1"),
                                    stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
            code = result.returncode
        except subprocess.TimeoutExpired as exc:
            stream.write(str(exc).encode("utf-8"))
            code = 124
        except (OSError, ValueError) as exc:
            stream.write(str(exc).encode("utf-8"))
            code = 127
    return CommandResult(code, time.perf_counter() - start, log)
