"""uf plan-exec <change>: the engine-neutral execution plan of an approved change (docs/reference/plan-exec.schema.json)."""

import argparse
import json
import re
import sys
from pathlib import Path

from ultra_flow import approval, project, state
from ultra_flow.contract import model

MAIN_AGENT = {"Research", "XS", "S"}


def _key(task_id: str) -> list:
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", task_id)]


def _task(change: str, t: dict) -> dict:
    return {"id": t["id"], "files": sorted(t["files"]), "tests": sorted(t["tests"]), "depends": sorted(t["depends"], key=_key),
            "branch": f"uf/{change}/{t['id']}", "check": f"uf task-done {change} {t['id']}"}


def waves(tasks: list[dict]) -> tuple[list[list[str]], list[str]]:
    """Task ids per wave: a task goes after its dependencies, into the first wave whose tasks share none of its files."""
    by_id = {t["id"]: t for t in tasks}
    placed: dict[str, int] = {}
    out: list[list[str]] = []
    overlaps = []
    left = sorted(by_id, key=_key)
    while left:
        ready = [i for i in left if all(d in placed for d in by_id[i]["depends"])]
        if not ready:
            raise state.StateError(f"tasks depend on each other in a cycle: {', '.join(left)}")
        for i in ready:
            w = max((placed[d] + 1 for d in by_id[i]["depends"]), default=0)
            while w < len(out) and (shared := [o for o in out[w] if set(by_id[o]["files"]) & set(by_id[i]["files"])]):
                overlaps += [f"{i} and {o} share {', '.join(sorted(set(by_id[o]['files']) & set(by_id[i]['files'])))}" for o in shared]
                w += 1
            out += [[] for _ in range(w + 1 - len(out))]
            out[w].append(i)
            placed[i] = w
            left.remove(i)
    return out, overlaps


def plan(p: project.Project, change: str) -> tuple[dict, list[str]]:
    """The plan and the notes for stderr; StateError when the change may not run."""
    contract = state.read_json(p.state / "changes" / change / "contract.json")
    problems = model.validate(contract)
    if problems:
        raise state.StateError(f"{change}: contract is invalid: {'; '.join(problems)}")
    why = approval.check(p.state, change)  # autonomous mode records its automatic approval the same way
    if why:
        raise state.StateError(why)
    cls = contract["class"]
    if cls not in MAIN_AGENT | {"M"}:
        raise state.StateError(f"{change}: class {cls} is not built from one plan; decompose it into child changes")
    head = {"schema_version": 1, "change": change, "class": cls, "base_branch": f"uf/{change}/main"}
    if cls in MAIN_AGENT:
        one = {"id": "main", "title": contract["name"], "files": model.files(contract),
               "tests": sorted({x for t in contract["tasks"] for x in t["tests"]}), "depends": []}
        return {**head, "tasks": [_task(change, one)], "waves": []}, [f"class {cls}: the main agent builds {change}; no waves"]
    ids, overlaps = waves(contract["tasks"])
    tasks = sorted((_task(change, t) for t in contract["tasks"]), key=lambda t: _key(t["id"]))
    return {**head, "tasks": tasks,
            "waves": [{"tasks": w, "isolation": "worktree" if len(w) > 1 else "none"} for w in ids]}, [
        f"{o}: separate waves" for o in overlaps]


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change")


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
        return 2
    try:
        result, notes = plan(p, args.change)
    except state.StateError as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    for n in notes:
        print(f"uf: {n}", file=sys.stderr)
    print(json.dumps(result, indent=1))
    return 0
