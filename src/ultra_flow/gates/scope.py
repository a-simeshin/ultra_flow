"""uf scope <change> [<task>]: check the builder's artifact in the working tree, not its report."""

import argparse
import subprocess
import sys
from pathlib import Path

from ultra_flow import formatting, journal, project, readiness, state
from ultra_flow.contract import model
from ultra_flow.gates import a4, b1, b3, b5, b6, b8, size, t13

ORDER = ["Research", "XS", "S", "M", "L"]
OUTSIDE_LIMIT = 2


def changed(p: project.Project, change: str | None, base: str | None = None) -> list[str]:
    from ultra_flow.scan.b1 import numstat

    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "-z"], cwd=p.root,
                         capture_output=True, text=True, check=True).stdout
    entries = out.split("\0")
    paths = [new for _, new, _ in numstat(p.root, base, None)] if base else []
    i = 0
    while i < len(entries):
        entry = entries[i]
        if len(entry) > 3:
            # a trailing slash is a nested repository or worktree (Workflow agents under .claude/worktrees/):
            # its changes are checked inside it, not read as a file of this checkout
            if (not base or entry.startswith("?? ")) and not entry.endswith("/"):
                paths.append(entry[3:])
            i += 1 if entry[0] not in "RC" else 2  # a rename is followed by its source path
        else:
            i += 1
    plan = f"openspec/changes/{change}/" if change else "openspec/changes/"
    return sorted(x for x in paths if not x.startswith((".ultra_flow/", plan)))


def worktree(p: project.Project, branch: str) -> Path | None:
    """The checkout of `branch` among the worktrees of the repository, if one has it."""
    out = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=p.root, capture_output=True, text=True, check=True).stdout
    for block in out.split("\n\n"):
        lines = block.splitlines()
        if f"branch refs/heads/{branch}" in lines:
            return Path(lines[0].removeprefix("worktree "))
    return None


def branch_changed(p: project.Project, change: str, branch: str, base: str) -> tuple[project.Project | None, list[str]]:
    """A parallel builder's work: its commits since `base` plus the uncommitted state of its own worktree."""
    tree = worktree(p, branch)
    if tree is None:  # no checkout: the commits are the whole artifact
        from ultra_flow.scan.b1 import numstat

        plan = f"openspec/changes/{change}/"
        return None, sorted(n for _, n, _ in numstat(p.root, base, branch) if not n.startswith((".ultra_flow/", plan)))
    builder = project.Project(tree, p.state)
    return builder, changed(builder, change, base)


def report(p: project.Project, change: str, task: str | None = None, branch: str | None = None,
           base: str | None = None) -> tuple[str, bool]:
    """The report text and whether it is clean; the result is appended to the change journal."""
    contract = state.read_json(p.state / "changes" / change / "contract.json")
    builder = p
    if branch:
        builder, files = branch_changed(p, change, branch, base or contract.get("base_sha") or "HEAD")
        p = builder or p
    tasks = contract["tasks"]
    if task is not None and task not in {t["id"] for t in tasks}:
        raise state.StateError(f"{change} has no task {task!r}")
    planned = model.files(contract)
    mine = model.files({"tasks": [t for t in tasks if task is None or t["id"] == task]})
    if builder:
        formatted, message, ok = formatting.format_changed(p, change)
    else:
        formatted, message, ok = [], "formatting: skipped, the branch has no worktree", True
    if not branch:
        files = changed(p, change)
    from ultra_flow import coexist

    foreign = coexist.foreign(p.root, files)
    files = [f for f in files if f not in foreign]
    if not files:
        signals = ["the builder produced nothing"]
        lines = [f"uf scope {change}: the working tree has no changes outside the change folder: the builder produced nothing."]
    else:
        outside = sorted(set(files) - set(planned))
        untouched = sorted(set(mine) - set(files))
        plan_class, _ = size.classify(p.root, planned)
        diff_class, why = size.classify(p.root, sorted(set(planned) | set(files)))
        lines = [f"uf scope {change}{' task ' + task if task else ''}: changed {', '.join(files)}"]
        if foreign:
            lines.append(f"foreign bookkeeping: {', '.join(foreign)}")
        if contract.get("kind") == "readiness":
            lines.append(readiness.WEAKENED)
        if outside:
            lines.append(f"outside Files: {', '.join(outside)}")
        if untouched:
            lines.append(f"unchanged files of task {task or '(all)'}: {', '.join(untouched)}")
        lines.append(f"size: planned {plan_class}, with the diff {diff_class} ({'; '.join(why)})")
        signals = []
        if untouched:
            signals.append(f"task {task or '(all)'} left {len(untouched)} of its files unchanged")
        if len(outside) > OUTSIDE_LIMIT:
            signals.append(f"{len(outside)} files outside Files")
        if ORDER.index(diff_class) > ORDER.index(plan_class):
            signals.append(f"class rose to {diff_class}")
    lines.append(message)
    if not ok:
        signals.append(message)
    if result := b1.evaluate(p, change, contract, "build"):
        lines.extend(size.lines(result["report"]))
        signals.append(result["reason"])
    if result := b5.evaluate(p, change, contract, "build"):
        signals.append(result["reason"])
    if result := b6.evaluate(p, change, contract):
        signals.append(result["reason"])
    if result := a4.evaluate(p, change, contract):
        signals.append(result["reason"])
    if result := t13.evaluate(p, change, contract):
        signals.append(result["reason"])
    if task is not None and (result := b3.evaluate(p, change, contract, task, files)):
        signals.append(result["reason"])
    if result := b8.evaluate(p, change, contract):
        if result["verdict"] == "fail":
            signals.append(result["reason"])
        else:
            lines.append(result["reason"])
    lines.append(f"ESCALATE: {'; '.join(signals)}" if signals else "escalate: no")
    journal.append(p.state, change, "scope", task=task, ok=not signals, signals=signals, formatted=formatted)
    return "\n".join(lines), not signals


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change")
    parser.add_argument("task", nargs="?")
    parser.add_argument("--branch", help="check a parallel builder's branch and its worktree instead of this working tree")
    parser.add_argument("--base", help="the commit the builder branched from (default: the contract's base_sha)")


def run(args: argparse.Namespace) -> int:
    from ultra_flow.next import render

    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
        return 2
    try:
        if args.base and not args.branch:
            raise ValueError("--base needs --branch")
        text, ok = report(p, args.change, args.task, args.branch, args.base)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    print(text)
    print(render(p, args.change))
    return 0 if ok else 1
