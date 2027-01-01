"""Codex sends apply_patch text instead of a single file path."""

import os
import re
import sys
import threading
from dataclasses import replace

from ultra_flow import runtimes
from ultra_flow.hooks.dialects import claude_code

KINDS = claude_code.KINDS
REQUIRED = claude_code.REQUIRED
render = claude_code.render
HEADER = re.compile(r"^\*\*\* (?:Add File|Delete File|Update File|Move to): (.+)$", re.MULTILINE)


def parse(name: str, payload: dict):
    event = claude_code.parse(name, payload, runtime="codex")
    if event.tool == "write":
        command = event.input.get("command")
        paths = HEADER.findall(command) if isinstance(command, str) else []
        event.input = {"paths": [p.strip() for p in paths]}
        if len(paths) == 1:
            event.input["file_path"] = paths[0].strip()
    return event


def expand(event):
    paths = event.input.get("paths") if event.tool == "write" else None
    if paths:
        return [replace(event, input={"file_path": path}) for path in paths]
    return [event]


def guarded(run, runtime: str = "codex"):
    """Return a blocking exit before the runtime kills the hook at its own deadline (a killed hook lets the write through)."""
    def timeout():
        print("uf: write check timed out", file=sys.stderr, flush=True)
        os._exit(2)

    timer = threading.Timer(runtimes.load(runtime)["hook_timeout_seconds"] - 2, timeout)
    timer.start()
    try:
        return run(runtime, "PreToolUse")
    finally:
        timer.cancel()
