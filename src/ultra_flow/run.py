"""Run declared project commands and retain their combined output."""

import os
import re
import shlex
import subprocess
import time
from pathlib import Path
from typing import NamedTuple

from ultra_flow.project import Project


class CommandResult(NamedTuple):
    exit_code: int
    duration: float
    log_path: Path


def _shell(cmd: str) -> bool:
    if os.name == "nt":
        return bool(re.search(r"[&|<>\n]|%[^%]+%", re.sub(r'"[^"]*"', "", cmd)))
    # Ignore literal operators inside quotes, but keep expansions in double quotes.
    unquoted = re.sub(r'''\\.|'[^']*'|"[^"$`]*"''', "", cmd)
    return bool(re.search(r"[|&;<>()$`*?\n]|(?:^|\s)~|^\s*\w+=", unquoted))


def run_project_command(project: Project, name: str, cmd: list[str] | str, timeout: float) -> CommandResult:
    directory = project.state / "runs/commands"
    directory.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-zA-Z0-9_.-]", "_", name)
    log = directory / f"{time.time_ns()}-{name}.log"
    start = time.monotonic()
    with log.open("wb") as stream:
        try:
            shell = isinstance(cmd, str) and _shell(cmd)
            if isinstance(cmd, str) and not shell and os.name != "nt":
                cmd = shlex.split(cmd)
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
    return CommandResult(code, time.monotonic() - start, log)
