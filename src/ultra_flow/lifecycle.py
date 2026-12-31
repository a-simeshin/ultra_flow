"""uf park, uf resume, uf cancel: stop or end a change without losing work.

uf never discards work: no hard reset, no checkout or restore of the tree, no clean, no forced branch delete.
An unmerged branch is listed with the command for the human to run.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from ultra_flow import journal, project, state


def _git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=check)


def worktrees(p: project.Project, change: str) -> list[Path]:
    """uf worktrees of the change: under .ultra_flow/worktrees/ on a branch uf/<change>/<name>."""
    out, found, path = _git(p.root, "worktree", "list", "--porcelain").stdout, [], None
    base = (p.state / "worktrees").resolve()
    for line in out.splitlines():
        if line.startswith("worktree "):
            path = Path(line[9:]).resolve()
        elif line.startswith("branch ") and path is not None:
            branch = line[7:].removeprefix("refs/heads/")
            if path.is_relative_to(base) and branch.startswith(f"uf/{change}/"):
                found.append(path)
    return found


def free_worktrees(p: project.Project, change: str) -> list[Path]:
    """Remove clean worktrees of the change; return the dirty ones, which are kept."""
    kept = []
    for wt in worktrees(p, change):
        if _git(wt, "status", "--porcelain").stdout.strip():
            kept.append(wt)
        else:
            _git(p.root, "worktree", "remove", str(wt))
    return kept


def branches(p: project.Project, change: str) -> list[str]:
    out = _git(p.root, "for-each-ref", "--format=%(refname:short)", f"refs/heads/uf/{change}/").stdout
    return sorted(set(out.split()))


def park(p: project.Project, change: str) -> list[str]:
    journal.append(p.state, change, "parked")
    kept = free_worktrees(p, change)
    lines = [f"parked {change}; its branches are kept"]
    lines += [f"kept {p.rel(wt)}: it has uncommitted edits" for wt in kept]
    return lines


def resume(p: project.Project, change: str) -> list[str]:
    journal.append(p.state, change, "resumed")
    s, names = journal.status(p.state, change), branches(p, change)
    where = f" on branch {', '.join(names)}" if names else ""
    task = f", task {s['task']} of {s['tasks']}" if s.get("task") else ""
    return [f"resumed {change}{where}: {s['state']}{task}"]


def cancel(p: project.Project, change: str, reason: str) -> list[str]:
    src, dst = p.state / "changes" / change, p.state / "changes" / "archive" / change
    if dst.exists():
        raise state.StateError(f"{p.rel(dst)} already exists")
    journal.append(p.state, change, "cancelled", reason=reason)
    kept = free_worktrees(p, change)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if _git(p.root, "ls-files", "--error-unmatch", str(src), check=False).returncode == 0:
        _git(p.root, "mv", str(src), str(dst))
    else:
        shutil.move(src, dst)
    lines = [f"cancelled {change}: moved to {p.rel(dst)}"]
    lines += [f"kept {p.rel(wt)}: it has uncommitted edits" for wt in kept]
    for b in branches(p, change):
        if any(_git(wt, "branch", "--show-current").stdout.strip() == b for wt in kept):
            lines.append(f"kept branch {b}: a kept worktree uses it")
        elif _git(p.root, "branch", "-d", b, check=False).returncode == 0:
            lines.append(f"deleted merged branch {b}")
        else:
            lines.append(f"kept unmerged branch {b}; to delete it run: git branch --delete --force {b}")
    return lines


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("change")


def add_cancel(p: argparse.ArgumentParser) -> None:
    p.add_argument("change")
    p.add_argument("--reason", required=True)


def _run(args: argparse.Namespace, action, after_change: bool = True) -> int:
    from ultra_flow.next import render

    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
        return 2
    if not (p.state / "changes" / args.change / "contract.json").is_file():
        print(f"uf: no open change {args.change!r}", file=sys.stderr)
        return 1
    try:
        lines = action(p, args.change)
        print("\n".join(lines))
        print(render(p, args.change) if after_change else render(p))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"uf: {getattr(exc, 'stderr', '') or exc}", file=sys.stderr)
        return 1
    return 0


def run_park(args: argparse.Namespace) -> int:
    return _run(args, park)


def run_resume(args: argparse.Namespace) -> int:
    return _run(args, resume)


def run_cancel(args: argparse.Namespace) -> int:
    return _run(args, lambda p, c: cancel(p, c, args.reason), after_change=False)
