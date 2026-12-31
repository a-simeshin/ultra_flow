"""Revert a merged change on a separate branch for approval and review."""

import argparse
import re
import subprocess
import sys
from graphlib import TopologicalSorter
from pathlib import Path
from shlex import quote

from ultra_flow import journal, project, state
from ultra_flow.approval_cli import _default_base
from ultra_flow.contract import cli, openspec
from ultra_flow.gates.size import classify
from ultra_flow.lifecycle import _git
from ultra_flow.next import render


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change")
    parser.add_argument("--commits", metavar="SHA,...", help="override commit discovery with comma-separated SHAs")


def _commits(p: project.Project, base: str, change: str, explicit: str | None, ancestors: tuple[str, ...] = ()) -> list[str]:
    openspec.check_name(change)
    if change in ancestors:
        raise ValueError(f"cycle in child changes at {change}")
    key = change if (p.state / "changes" / change).is_dir() else f"archive/{change}"
    path = p.state / "changes" / key / "contract.json"
    children = state.read_json(path).get("children", []) if path.exists() else []
    graph = {}
    for child in children:
        if isinstance(child, str):
            graph[child] = []
        elif isinstance(child, dict) and child.get("name"):
            graph[child["name"]] = child.get("depends", [])
        else:
            raise ValueError(f"invalid child in {path}")
    commits = []
    for child in reversed(list(TopologicalSorter(graph).static_order())):
        if child not in graph:
            raise ValueError(f"unknown child dependency: {child}")
        commits.extend(_commits(p, base, child, None, (*ancestors, change)))

    if explicit is not None:
        refs = [s.strip() for s in explicit.split(",")]
    else:
        refs = [e.get("merge") or e.get("sha") for e in journal.read(p.state, key) if e["event"] == "done"]
        refs = [s for s in refs if s]
    if refs:
        shas = set()
        for ref in refs:
            if not isinstance(ref, str) or not re.fullmatch(r"[a-fA-F0-9]{4,64}", ref):
                raise ValueError(f"invalid commit SHA: {ref!r}")
            shas.add(_git(p.root, "rev-parse", "--verify", f"{ref}^{{commit}}").stdout.strip())
        if len(shas) == 1:
            return commits + list(shas)
        history = _git(p.root, "rev-list", "--topo-order", *shas).stdout.splitlines()
        return commits + [sha for sha in history if sha in shas]

    merges = _git(p.root, "log", "--first-parent", "--merges", "--format=%H", "--fixed-strings",
                  f"--grep=uf/{change}/", base).stdout.splitlines()
    if not merges and not commits:
        raise ValueError(f"no commits found for {change}, specify --commits <sha,...>")
    return commits + merges


def _plan(p: project.Project, wt: Path, name: str, change: str, base: str, commits: dict[str, list[str]]) -> None:
    files = set()
    for sha, options in commits.items():
        paths = _git(wt, "diff-tree", "--root", "--no-commit-id", "--name-only", "--no-renames", "-r", "-z",
                     *([f"{sha}^1"] if options else []), sha).stdout
        files.update(filter(None, paths.split("\0")))
    branch = quote(f"uf/{name}/main")
    contract = {
        "schema_version": state.SCHEMA_VERSION, "name": name, "source": "manual", "mode": "owner",
        "class": classify(p.root, sorted(files))[0], "limits": {}, "issue": None, "base_sha": base,
        "plan_hash": None, "scenarios": [],
        "tasks": [{"id": "1", "title": f"Revert {change}", "files": sorted(files), "depends": [],
                   "tests": [f"git diff --check {base} {branch}"]}],
    }
    rel = Path(".ultra_flow/changes") / name / "contract.json"
    state.write_json(wt / rel, contract)
    _git(wt, "add", "-f", "--", str(rel))
    _git(wt, "commit", "-m", f"Plan revert of {change}")
    # The tracked plan lives on the new branch. Keep its local copy available to uf approve.
    if _git(p.root, "check-ignore", "-q", "--", str(rel), check=False).returncode:
        exclude = _git(p.root, "rev-parse", "--path-format=absolute", "--git-path", "info/exclude").stdout.strip()
        Path(exclude).parent.mkdir(parents=True, exist_ok=True)
        with Path(exclude).open("a", encoding="utf-8") as f:
            f.write(f"\n/{rel.as_posix()}\n")
    state.write_json(p.state / "changes" / name / "contract.json", contract)


def run(args: argparse.Namespace) -> int:
    p = cli.find_project(args)
    if p is None:
        return 2
    try:
        base_ref = _default_base(p.root)
        base = _git(p.root, "rev-parse", base_ref).stdout.strip()
        commits = {}
        for sha in _commits(p, base, args.change, args.commits):
            parents = _git(p.root, "show", "-s", "--format=%P", sha).stdout.split()
            commits[sha] = ["-m", "1"] if len(parents) > 1 else []
        name = cli.unique_name(p, f"revert-{args.change}")
        branch = f"uf/{name}/main"
        wt = p.state / "worktrees" / name
        _git(p.root, "worktree", "add", "-b", branch, str(wt), base)
        _plan(p, wt, name, args.change, base, commits)
        remaining = iter(commits.items())
        for sha, options in remaining:
            result = _git(wt, "revert", "--no-edit", *options, sha, check=False)
            if result.returncode:
                files = _git(wt, "diff", "--name-only", "--diff-filter=U", "-z").stdout.split("\0")
                print(result.stderr or result.stdout, file=sys.stderr)
                conflicts = [wt / f for f in files if f]
                print(render(p, name, files=conflicts or [wt]))
                print(f"Revert of {sha} stopped on {branch} in {wt}.")
                if conflicts:
                    print("Resolve and stage conflicts there, then run git revert --continue.")
                for pending, flags in remaining:
                    print("Then run git revert --no-edit", *flags, pending)
                return 1
        _git(p.root, "worktree", "remove", str(wt))
        print(render(p, name))
        print(f"After approval, run git push -u origin {quote(branch)}")
        print(f"gh pr create --head {quote(branch)} --base {quote(base_ref.removeprefix('origin/'))}")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"uf: {getattr(exc, 'stderr', '') or exc}", file=sys.stderr)
        return 1
