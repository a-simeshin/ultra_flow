"""Which uf project an action belongs to: resolved from its target, never from the session start."""

import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from ultra_flow import runtimes
from ultra_flow.hooks.event import Event

STATE = ".ultra_flow"
GITATTRIBUTES = ".ultra_flow/** text eol=lf"


def gitattributes_fragment(root: Path) -> str | None:
    """The .gitattributes line setup proposes so uf state stays LF, or None when the repository has it."""
    path = root / ".gitattributes"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    return None if GITATTRIBUTES in (line.strip() for line in lines) else GITATTRIBUTES


@dataclass(frozen=True)
class Project:
    root: Path  # the checkout the action happens in
    state: Path  # its .ultra_flow/, shared by every worktree of the repository

    def rel(self, path: Path) -> str:
        return path.resolve().relative_to(self.root.resolve()).as_posix()


V1_MESSAGE = "Remove v1 with its own uninstall.sh, then run setup."


def is_v1_installed(project: Project) -> bool:
    hooks = project.root / ".claude/hooks"
    return hooks.is_dir() and ((hooks / "validators").is_dir() or any(
        (hooks / name).is_file() for name in ("change_gate.py", "change_scope.py", "context_router.py")
    ))


def fold(path: str) -> str:
    """The form paths are compared in: case-insensitive on Windows and macOS, as their file systems are."""
    return path.casefold() if sys.platform in ("win32", "darwin") else path


def same_path(a: str, b: str) -> bool:
    return fold(a) == fold(b)


def _main_checkout_state(worktree: Path) -> Path | None:
    # only in a linked worktree: keeps git off the common path
    r = subprocess.run(["git", "-C", str(worktree), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       capture_output=True, text=True, check=False)
    if r.returncode != 0:
        return None
    state = Path(r.stdout.strip()).parent / STATE
    return state if state.is_dir() else None


def find(start: Path, *, shared: bool = False) -> Project | None:
    start = start.resolve()
    for d in (start, *start.parents):
        if (d / ".git").is_file():  # a linked worktree: the main checkout's state wins over a committed copy
            state = _main_checkout_state(d)
            if state:
                return Project(d, state)
            return Project(d, d / STATE) if (d / STATE).is_dir() and not shared else None
        if (d / STATE).is_dir():
            return Project(d, d / STATE)
        if (d / ".git").is_dir():  # a repository without uf: a uf project around it does not own it
            return None
    return None


def mcp_write(event: Event) -> None:
    """A tool that a coexistence descriptor (shipped or the project's) declares in write_mcp_tools becomes a write."""
    name = event.raw.get("tool_name")
    if event.kind != "pre_tool" or event.tool is not None or not isinstance(name, str):
        return
    project = find(Path(event.cwd))
    # ponytail: every descriptor counts, detected or not: a tool of an absent framework is never called anyway
    for d in (Path(__file__).parent / "coexist", *([project.state / "coexist"] if project else [])):
        for f in sorted(d.glob("*.toml")):
            try:
                tools = tomllib.loads(f.read_text(encoding="utf-8")).get("write_mcp_tools", [])
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
                continue
            for t in tools if isinstance(tools, list) else []:
                if isinstance(t, dict) and t.get("name") == name and isinstance(t.get("path_key"), str):
                    event.tool, event.path_key = "write", t["path_key"]
                    return


def target(event: Event) -> Path | None:
    for key in [event.path_key] * bool(event.path_key) + runtimes.load(event.runtime)["path_keys"]:
        if event.input.get(key):
            p = Path(event.input[key])
            return p if p.is_absolute() else Path(event.cwd) / p
    return None


def resolve(event: Event) -> Project | None:
    path = target(event)
    return find(path.parent if path else Path(event.cwd))
