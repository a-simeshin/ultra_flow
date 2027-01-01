"""A2: the check.full snapshot at a base SHA (known failures and flaky tests), cached by SHA, and the quarantine list."""

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

from ultra_flow import config, junit, state
from ultra_flow.approval_cli import _default_base, _git, _project
from ultra_flow.project import STATE, Project
from ultra_flow.run import run_project_command
from ultra_flow.stacks.detect import native_commands

QUARANTINE = "quarantine.toml"


def resolve(root: Path, sha: str | None = None) -> str:
    """The commit to snapshot: `sha`, or the default branch HEAD."""
    return _git(root, "rev-parse", "--verify", f"{sha or _default_base(root)}^{{commit}}").strip()


def _files(root: Path, state_dir: Path, sha: str) -> list[Path]:
    """The user cache first (shared by every worktree of the repository), then the project fallback."""
    common = Path(_git(root, "rev-parse", "--git-common-dir").strip())
    repo = hashlib.sha256(str((root / common).resolve()).encode()).hexdigest()[:16]
    home = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "ultra_flow/baseline" / repo
    return [home / f"{sha}.json", state_dir / "runs/baseline" / f"{sha}.json"]


def cached(p: Project, sha: str) -> dict | None:
    for path in _files(p.root, p.state, sha):
        if path.is_file():
            return state.read_json(path)
    return None


def quarantine(state_dir: Path) -> set[str]:
    """Quarantined test ids from .ultra_flow/quarantine.toml: schema_version = 1, [[test]] id, reason, added_by, added_at."""
    path = state_dir / QUARANTINE
    if not path.is_file():
        return set()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise state.StateError(f"{path}: {exc}") from exc
    if data.get("schema_version") != 1 or not isinstance(data.get("test", []), list):
        raise state.StateError(f"{path}: expected schema_version = 1 and [[test]] tables")
    ids = set()
    for entry in data.get("test", []):
        if not isinstance(entry, dict) or not all(isinstance(entry.get(k), str) and entry[k]
                                                  for k in ("id", "reason", "added_by", "added_at")):
            raise state.StateError(f"{path}: each [[test]] needs id, reason, added_by and added_at")
        ids.add(entry["id"])
    return ids


def failed_ids(result: junit.Result) -> set[str]:
    return {t.id for t in result.tests if t.outcome in ("failed", "error")}


def new_failures(result: junit.Result, baseline: dict, quarantined: set[str]) -> list[str]:
    """Failures a task answers for: not known at the base SHA and not quarantined."""
    return sorted(failed_ids(result) - set(baseline.get("known", [])) - quarantined)


def _run(p: Project, index: int, cmd, settings: dict, attempt: int) -> set[str]:
    started = time.time_ns()
    run = run_project_command(p, f"baseline-{index}-{attempt}", cmd, settings.get("check.full_timeout_s", (None,))[0],
                              check_tree=False)  # a throwaway worktree: new files there are nobody's change
    try:
        failed = failed_ids(junit.parse_check(settings, settings.get("check.junit", (None,))[0] or (), cwd=p.root, since_ns=started))
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        failed = set()
    if run.exit_code and not failed:  # no per-test report: the command itself is the unit
        failed = {f"check.full::{index}"}
    return failed


def compute(p: Project, sha: str) -> dict:
    """Run check.full in a detached worktree at `sha`, rerun failing commands once, classify; the worktree is removed."""
    cfg = config.load(p.state)
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "tree"
        _git(p.root, "worktree", "add", "--detach", "-q", str(tree), sha)
        try:
            committed = tree / STATE / "config.toml"
            entries = config._read(committed if committed.is_file() else p.state / "config.toml").get("paths", [])
            work = Project(tree, p.state)
            known, flaky = set(), set()
            for index, entry in enumerate(entries):
                checks = native_commands(entry).get("check", {}) if isinstance(entry, dict) else {}
                if not isinstance(checks, dict) or not checks.get("full"):
                    continue
                settings = cfg | {f"check.{key}": (value, "project") for key, value in checks.items()}
                first = _run(work, index, checks["full"], settings, 1)
                # ponytail: reruns the whole command; per-test rerun arrives with stack packs
                second = _run(work, index, checks["full"], settings, 2) if first else set()
                known |= first & second
                flaky |= first ^ second
        finally:
            _git(p.root, "worktree", "remove", "--force", str(tree))
    return {"schema_version": state.SCHEMA_VERSION, "sha": sha, "known": sorted(known), "flaky": sorted(flaky)}


def snapshot(p: Project, sha: str) -> tuple[dict, bool]:
    """The baseline for `sha` and whether it came from the cache."""
    if data := cached(p, sha):
        return data, True
    data = compute(p, sha)
    home, fallback = _files(p.root, p.state, sha)
    try:
        state.write_json(home, data)
    except OSError:  # home is not writable
        state.ensure_runs_dir(p.state / "runs")
        state.write_json(fallback, data)
    return data, False


def proposal(data: dict, quarantined: set[str]) -> str:
    """Flaky tests as a quarantine.toml proposal; uf never writes the file, a change does."""
    flaky = [t for t in data["flaky"] if t not in quarantined]
    if not flaky:
        return ""
    day = time.strftime("%Y-%m-%d")
    rows = "".join(f'\n[[test]]\nid = "{t}"\nreason = "flaky at {data["sha"][:12]}"\nadded_by = ""\nadded_at = "{day}"\n'
                   for t in flaky)
    return (f"Flaky tests found. Propose them through a change that lists .ultra_flow/{QUARANTINE} in Files:\n"
            f"schema_version = 1\n{rows}")


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("--sha", help="commit to snapshot (default: the default branch HEAD)")


def run(args: argparse.Namespace) -> int:
    p = _project(args)
    if p is None:
        return 2
    try:
        sha = resolve(p.root, args.sha)
        data, hit = snapshot(p, sha)
        quarantined = quarantine(p.state)
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    print(f"baseline {sha[:12]}{' (cached)' if hit else ''}: {len(data['known'])} known failures, {len(data['flaky'])} flaky")
    for test in data["known"]:
        print(f"known: {test}")
    if text := proposal(data, quarantined):
        print(text)
    return 0
