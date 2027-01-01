"""A3: run project formatters on changed files before checking the builder's work."""

import argparse
import shlex
import subprocess
import sys
from pathlib import Path

from ultra_flow import config, project
from ultra_flow.principles import config as principles
from ultra_flow.principles.doctor import TIMEOUT
from ultra_flow.run import run_project_command


def _matching(root, files, pattern):
    if pattern == "**" or not files:
        return files
    if hasattr(Path, "full_match"):
        return [f for f in files if Path(f).full_match(pattern)]
    # Python 3.12 only supports recursive globs on disk, and a final ** selects directories.
    matches = set(root.glob(pattern + "/*" if pattern.split("/")[-1] == "**" else pattern))
    return [f for f in files if root / f in matches]


def format_changed(p: project.Project, change: str | None = None, base: str | None = None) -> tuple[list[str], str, bool]:
    return _format(p, change=change, base=base)


def format_written(p: project.Project, name: str) -> tuple[list[str], str, bool]:
    from ultra_flow.stacks.detect import mapping, native_commands

    _, entry = mapping(p.state, Path(name))
    command = native_commands(entry).get("format")
    return _format(p, written=name, command=command)


def _format(p, *, change=None, base=None, written=None, command=None):
    from ultra_flow.gates.scope import changed

    paths = config._read(p.state / "config.toml").get("paths", [])
    entries = [entry for entry in paths if isinstance(entry, dict) and entry.get("format") and "path" not in entry]
    if command:
        entries = [{"format": command}]
    if not entries:
        return [], "A3: no formatter configured", True
    selection = principles.read(p.state).get("principles", {}).get("A3", {})
    if not selection.get("enabled", True) or selection.get("mode") == "off":
        return [], "A3: disabled", True
    files = []
    for name in [written] if written else changed(p, change, base):
        path = p.root / name
        if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(p.root.resolve()):
            files.append(name)
    formatted = []
    for index, entry in enumerate(entries):
        cmd = entry["format"]
        if isinstance(cmd, str):
            cmd = shlex.split(cmd)
        if not isinstance(cmd, list) or not all(isinstance(arg, str) for arg in cmd):
            raise config.ConfigError("A3: format must be a command string or a list of arguments")
        if command and "{files}" not in cmd:
            cmd = [*cmd, "{files}"]
        if (not command and not entry.get("glob")) or cmd.count("{files}") != 1 or cmd[0] == "{files}":
            raise config.ConfigError("A3: each formatter needs a glob and a {files} argument")
        selected = files if command else _matching(p.root, files, entry["glob"])
        if not selected:
            continue
        args = [f"./{f}" if f.startswith("-") else f for f in selected]
        slot = cmd.index("{files}")
        argv = cmd[:slot] + args + cmd[slot + 1:]
        result = run_project_command(p, f"format-{index}", argv, TIMEOUT)
        if result.exit_code:
            error = f"A3: formatter failed (exit {result.exit_code}, log {result.log_path})"
            return formatted, error, selection.get("mode") == "warn"
        formatted.extend(selected)
        with result.log_path.open("a", encoding="utf-8") as log:
            log.write(f"\nA3: formatted {shlex.join(selected)}\n")
    return formatted, f"A3: formatted {shlex.join(formatted)}" if formatted else "A3: no matching changes", True


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--changed", required=True, action="store_true")
    parser.add_argument("--base")


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
        return 2
    try:
        _, message, ok = format_changed(p, base=args.base)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    print(message)
    return 0 if ok else 1
