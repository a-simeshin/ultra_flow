"""uf task-start / uf task-done <change> <task>: check a task's base and artifact, never the builder's report.

The verdict is printed as JSON for engines (docs/reference/task-done.schema.json) and kept in
.ultra_flow/runs/<change>/<task>.json.
"""

import argparse
import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from ultra_flow import journal, plan_exec, project, state
from ultra_flow.gates.scope import worktree


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)


def _planned(p: project.Project, change: str, task: str) -> tuple[dict, dict, list[str]]:
    """The plan, the task in it, and the branches the task must start from: the change branch and its Depends."""
    plan, _ = plan_exec.plan(p, change)
    tasks = {t["id"]: t for t in plan["tasks"]}
    if task not in tasks:
        raise state.StateError(f"{change} has no task {task!r} (tasks: {', '.join(tasks)})")
    t = tasks[task]
    return plan, t, [plan["base_branch"], *(tasks[d]["branch"] for d in t["depends"])]


def base_problems(root: Path, branch: str, bases: list[str]) -> list[str]:
    """Every base must be an ancestor of the task branch (Claude Code worktrees start at the default branch)."""
    if _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode:
        return [f"branch {branch} does not exist"]
    problems = []
    for base in bases:
        if _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{base}").returncode:
            problems.append(f"base {base} does not exist")
        elif _git(root, "merge-base", "--is-ancestor", base, branch).returncode:
            problems.append(f"{branch} does not start at {base}: run `git rebase {base} {branch}` before writing")
    return problems


def check(p: project.Project, change: str, task: str, tree: Path | None = None) -> dict:
    plan, t, bases = _planned(p, change, task)
    branch = t["branch"]
    problems = base_problems(p.root, branch, bases)
    commits, files, checks = [], [], None
    if not problems:
        exclude = [f"^{b}" for b in bases]
        commits = _git(p.root, "rev-list", "--reverse", branch, *exclude).stdout.split()
        files = sorted(set(_git(p.root, "log", "--name-only", "--format=", branch, *exclude).stdout.split("\n")) - {""})
        if not commits:
            problems.append("no work committed: the task branch has no commits over its base")
        allowed = set(t["files"]) | set(t["tests"])
        plan_dir = f"openspec/changes/{change}/"
        outside = [f for f in files if f not in allowed and not f.startswith((".ultra_flow/", plan_dir))]
        if outside:
            problems.append(f"outside Files of task {task}: {', '.join(outside)}")
        tree = tree or worktree(p, branch)
        if tree is None:
            problems.append(f"no checkout of {branch} to run the task's tests: pass --worktree")
        else:
            head = _git(tree, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
            if head != branch:
                problems.append(f"{tree} has {head} checked out, not {branch}")
            dirty = _git(tree, "status", "--porcelain", "--untracked-files=all").stdout.splitlines()
            if dirty:
                problems.append(f"uncommitted in {tree}: {', '.join(line[3:] for line in dirty)}")
            else:
                from ultra_flow.validators import check_fast

                contract = state.read_json(p.state / "changes" / change / "contract.json")
                merge_base = _git(p.root, "merge-base", plan["base_branch"], branch).stdout.strip()
                result, failures = check_fast(project.Project(tree, p.state), change, {**contract, "base_sha": merge_base},
                                              {"id": task, "files": t["files"], "tests": t["tests"]})
                checks = asdict(result)
                problems += failures
    verdict = {"schema_version": 1, "change": change, "task": task, "branch": branch, "bases": bases,
               "ok": not problems, "commits": commits, "files": files, "checks": checks, "problems": problems}
    state.write_json(p.state / "runs" / change / f"{task}.json", verdict)
    journal.append(p.state, change, "task_done", task=task, ok=not problems, problems=problems)
    return verdict


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change")
    parser.add_argument("task")
    parser.add_argument("--worktree", type=Path, help="the checkout of the task branch (default: found among git worktrees)")


def add_start(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change")
    parser.add_argument("task")


def _project(args: argparse.Namespace) -> project.Project | None:
    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
    return p


def run(args: argparse.Namespace) -> int:
    p = _project(args)
    if p is None:
        return 2
    try:
        verdict = check(p, args.change, args.task, args.worktree.resolve() if args.worktree else None)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(verdict, indent=1))
    return 0 if verdict["ok"] else 1


def run_start(args: argparse.Namespace) -> int:
    """The first step of a task: refuse to build on a wrong base."""
    p = _project(args)
    if p is None:
        return 2
    try:
        _, t, bases = _planned(p, args.change, args.task)
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    problems = base_problems(p.root, t["branch"], bases)
    journal.append(p.state, args.change, "task_start", task=args.task, ok=not problems, problems=problems)
    for line in problems:
        print(f"uf: {line}", file=sys.stderr)
    if not problems:
        print(f"uf: {t['branch']} starts at {', '.join(bases)}")
    return 1 if problems else 0
