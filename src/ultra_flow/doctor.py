"""Check project readiness or measure installed hook latency."""

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter

# The hook latency budget at p95. Windows starts processes slower: hosted windows-latest runners measured p95
# 73-80 ms in one run and 99-122 ms in another for the same hook code, so Windows gets a measured 150 ms.
BUDGET_MS = 150 if sys.platform == "win32" else 100
# 200 samples: with 50, p95 was the third-worst run and two scheduler hiccups on a shared CI VM failed the gate
# at p50 = 41 ms; with 200 it takes ten slow runs to move p95.
SAMPLES = 200
WARMUP = 20
TOOLS = {"claude-code": ("Write", "Read"), "gigacode": ("write_file", "read_file")}


def timings(runtime: str, write: dict, read: dict, cache: Path, *, fixture=False) -> list[tuple[str, float]]:
    """(event kind, ms) per sample of `uf hook <runtime> PreToolUse`, after WARMUP runs, alternating write and read."""
    env = dict(os.environ, XDG_CACHE_HOME=str(cache))
    events = [json.dumps(event).encode() for event in (write, read)]
    samples = []
    for i in range(-WARMUP, SAMPLES):  # WARMUP is even, so sample 0 is a write
        start = perf_counter()
        result = subprocess.run(["uf", "hook", runtime, "PreToolUse"], input=events[i % 2], stdout=subprocess.PIPE, env=env, check=True)
        elapsed = (perf_counter() - start) * 1000
        if fixture and i % 2 == 0 and b"outside Files" not in result.stdout:
            raise RuntimeError(f"{runtime}: expected a scope denial, got {result.stdout!r}")
        if fixture and i % 2 and result.stdout.strip():
            raise RuntimeError(f"{runtime}: unexpected fixture verdict {result.stdout!r}")
        if i >= 0:
            samples.append(("write" if i % 2 == 0 else "read", elapsed))
    return samples


def p95(samples: list[float]) -> float:
    return sorted(samples)[math.ceil(0.95 * len(samples)) - 1]  # nearest rank


def measure(runtime: str, write: dict, read: dict, cache: Path, *, fixture=False) -> float:
    samples = [ms for _, ms in timings(runtime, write, read, cache, fixture=fixture)]
    worst = p95(samples)
    print(f"{runtime} PreToolUse: p50={median(samples):.2f} ms p95={worst:.2f} ms (budget {BUDGET_MS} ms)", flush=True)
    return worst


def network_mount(root: Path) -> bool:
    if sys.platform == "win32":
        return str(root).startswith("\\\\")
    try:
        if sys.platform == "darwin":
            mounts = subprocess.check_output(["/sbin/mount"], text=True).splitlines()
            for line in mounts:
                path, _, options = line.partition(" on ")[2].rpartition(" (")
                if path and root.is_relative_to(path) and options.split(",")[0] in {"nfs", "smbfs", "afpfs", "webdav"}:
                    return True
            return False
        mounts = Path("/proc/mounts").read_text().splitlines()
    except (OSError, subprocess.CalledProcessError):
        return False
    matches = {}
    for line in mounts:
        _, path, kind, *_ = line.split()
        mount = Path(path.replace(r"\040", " "))
        if root.is_relative_to(mount):
            matches[len(mount.parts)] = kind
    return bool(matches) and matches[max(matches)] in {"nfs", "nfs4", "cifs", "smb3", "fuse.sshfs"}


def diagnose(runtime: str, write: dict) -> None:
    import cProfile

    from ultra_flow import project
    from ultra_flow.hooks import fast, runner, snapshot
    from ultra_flow.modules import protocol

    start = perf_counter()
    subprocess.run([sys.executable, "-c", "pass"], check=True)
    startup = (perf_counter() - start) * 1000
    # Profile a separate probe so instrumentation never affects the gate.
    payload = json.dumps({**write, "session_id": ""})
    with cProfile.Profile() as profile:
        if fast.decide(runtime, "PreToolUse", payload) is fast.SLOW:
            runner.run(runtime, "PreToolUse", payload)
    times = {entry.code: entry.totaltime * 1000 for entry in profile.getstats()}
    parts = {"interpreter start": startup, "project resolution": times.get(project.find.__code__, 0),
             "snapshot read": times.get(snapshot.load.__code__, 0), "process modules": times.get(protocol.run.__code__, 0)}
    print("Write probe: " + ", ".join(f"{name} {ms:.2f} ms" for name, ms in parts.items()))
    print(f"Slowest measured component: {max(parts, key=parts.get)}. Check disk speed and hook imports.")
    if network_mount(Path(write["cwd"])):
        print("Network file system detected. Compare with a local checkout.")
    if sys.platform == "win32":
        print("Check whether Windows Defender is scanning Python or project files.")


def add(parser):
    parser.add_argument("-C", dest="project", metavar="PATH", default=argparse.SUPPRESS)
    parser.add_argument("--plan", action="store_true", help="refresh the setup readiness plan")
    parser.add_argument("--dismiss", metavar="ID", help="hide a setup step from the plan and Next")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true")
    output.add_argument("--stack", type=Path, help="execute a trusted local pack's checks on copies of its fixtures")
    output.add_argument("--perf", action="store_true", help="measure PreToolUse latency")
    parser.add_argument("--verify", action="store_true", help="also check PyPI attestations and yanked releases (network)")


# A cold toolchain build (Swift, Gradle) on a CI runner takes minutes; 60 s timed out on Linux.
FIXTURE_TIMEOUT = 600


def _stack(directory: Path) -> int:
    from ultra_flow import junit, providers, stacks
    from ultra_flow.run import _execute
    from ultra_flow.stacks.detect import native_commands

    try:
        if not (directory / "pack.toml").is_file():
            raise ValueError(f"{directory}: expected a local pack with pack.toml")
        problems = stacks.check(directory)
        if problems:
            raise ValueError(", ".join(problems))
        stack = stacks.load(directory)
        commands = native_commands(stack.get("commands", {}))
        if checks := stack.get("providers"):
            with tempfile.TemporaryDirectory() as tmp:
                problems = list(providers.fixture_problems(Path(tmp), directory, checks, project=False))
                if problems:
                    raise ValueError(", ".join(problems))
        for level in ("fast", "full"):
            cmd = commands.get("check", {}).get(level)
            if not cmd:
                raise ValueError(f"missing commands.check.{level}")
            for name in ("failing", "passing"):
                with tempfile.TemporaryDirectory() as tmp:
                    root = shutil.copytree(directory / "fixtures" / name, Path(tmp) / name)
                    existing = {p: p.stat().st_mtime_ns for p in root.rglob("*.xml")}
                    with tempfile.TemporaryFile() as log:
                        code = _execute(root, cmd, FIXTURE_TIMEOUT, log)
                        failed = code != 0
                        if commands.get("junit"):
                            reports = [p for p in root.rglob("*.xml") if p.stat().st_mtime_ns != existing.get(p)]
                            result = junit.parse(reports)
                            if not result.executed or any(test.outcome == "error" for test in result.tests) or bool(result.failed) != failed:
                                raise ValueError(f"{name}: expected completed tests matching exit {code}")
                        print(f"check.{level} {name}: {'fail' if failed else 'pass'}")
                        if failed != (name == "failing"):
                            log.seek(0)
                            raise ValueError(f"{name}: unexpected exit {code} {log.read().decode(errors='replace')}")
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    return 0


def run(args) -> int:
    if (args.dismiss is not None and not args.plan) or (args.plan and args.perf):
        print("uf: --dismiss requires --plan, which cannot be combined with --perf", file=sys.stderr)
        return 2
    if args.stack:
        return _stack(args.stack)
    if not args.perf:
        from ultra_flow.principles.doctor import readiness

        return readiness(Path(args.project), args.json, args.verify, plan=args.plan, dismiss=args.dismiss)

    from ultra_flow.modules.builtins import PLAN

    root = Path(args.project).resolve()
    # A planning path reaches custom modules even without an approved change.
    target = {"file_path": str(root / PLAN / "uf-perf.md")}
    with tempfile.TemporaryDirectory() as cache:
        for runtime, (write, read) in TOOLS.items():
            event = {"cwd": str(root), "session_id": "doctor", "hook_event_name": "PreToolUse"}
            probe = dict(event, tool_name=write, tool_input=dict(target, content="hello"))
            if measure(runtime, probe, dict(event, tool_name=read, tool_input=target), Path(cache)) > BUDGET_MS:
                diagnose(runtime, probe)
    return 0
