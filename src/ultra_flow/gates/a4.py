"""A4: builders work on the change branch, never on the default branch. uf prints the fix; it never rewrites history."""

import subprocess
from pathlib import Path

from ultra_flow import approval, project, state
from ultra_flow.approval_cli import _default_base
from ultra_flow.gates import evaluate_principle


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False).stdout.strip()


def _on_default(root: Path) -> str | None:
    """The default branch name when HEAD is on it, else None."""
    current = _git(root, "branch", "--show-current")
    try:
        default = _default_base(root).removeprefix("origin/")
    except (OSError, state.StateError):  # a repository before its first commit has no branch refs yet
        default = current if current in ("main", "master") else None
    return current if current and current == default else None


def check(root: Path, change: str, contract: dict, branch: str | None = None) -> dict:
    """After a builder: commits after the base on the default branch fail."""
    base = contract.get("base_sha")
    on = _on_default(root)
    if not base or not on or _git(root, "rev-list", "--count", f"{base}..HEAD") in ("", "0"):
        return {"verdict": "pass"}
    target = branch if branch and branch != on else change
    return {"verdict": "fail", "reason": f"A4: builder committed on {on}; move the commits to the change branch:\n"
                                         f"  git branch {target} && git reset --keep {base}\n  git switch {target}"}


def start(root: Path, change: str) -> dict:
    """Before a task: the build does not start on the default branch."""
    if on := _on_default(root):
        return {"verdict": "fail", "reason": f"A4: the build of {change} would start on {on}; create the change branch first:\n"
                                             f"  git switch -c {change}"}
    return {"verdict": "pass"}


def evaluate(p: project.Project, name: str, contract: dict, phase: str = "build") -> dict | None:
    branch = (approval.read(p.state, name) or {}).get("branch")
    run = (lambda _: start(p.root, name)) if phase == "start" else (lambda _: check(p.root, name, contract, branch))
    return evaluate_principle(p, name, "a4", run)
