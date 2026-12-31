"""Which uf project an action belongs to: resolved from its target, never from the session start."""

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from ultra_flow import runtimes
from ultra_flow.hooks.event import Event

STATE = ".ultra_flow"


@dataclass(frozen=True)
class Project:
    root: Path  # the checkout the action happens in
    state: Path  # its .ultra_flow/, shared by every worktree of the repository

    def rel(self, path: Path) -> str:
        return path.resolve().relative_to(self.root.resolve()).as_posix()


def same_path(a: str, b: str) -> bool:
    return a.casefold() == b.casefold() if sys.platform in ("win32", "darwin") else a == b


def _main_checkout_state(worktree: Path) -> Path | None:
    # only for a worktree without its own .ultra_flow/: keeps git off the common path
    r = subprocess.run(["git", "-C", str(worktree), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       capture_output=True, text=True, check=False)
    if r.returncode != 0:
        return None
    state = Path(r.stdout.strip()).parent / STATE
    return state if state.is_dir() else None


def find(start: Path) -> Project | None:
    start = start.resolve()
    for d in (start, *start.parents):
        if (d / STATE).is_dir():
            return Project(d, d / STATE)
        if (d / ".git").is_file():  # a linked worktree: .git is a file pointing at the main repository
            state = _main_checkout_state(d)
            return Project(d, state) if state else None
        if (d / ".git").is_dir():  # a repository without uf: a uf project around it does not own it
            return None
    return None


def target(event: Event) -> Path | None:
    for key in runtimes.load(event.runtime)["path_keys"]:
        if event.input.get(key):
            p = Path(event.input[key])
            return p if p.is_absolute() else Path(event.cwd) / p
    return None


def resolve(event: Event) -> Project | None:
    path = target(event)
    return find(path.parent if path else Path(event.cwd))
