"""Check the plan and OpenSpec delta before requesting human approval."""

import argparse
import re
import sys

from ultra_flow import approval, config, modules, ponytail, project, state
from ultra_flow.contract import cli, model, openspec
from ultra_flow.gates import b1, b5, b8, size

PURPOSE = re.compile(r"^## Purpose[ \t]*\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)


def lint(p: project.Project, name: str, contract: dict) -> list[str]:
    change = p.root / "openspec/changes" / name
    problems = []
    scenarios = contract.get("scenarios", [])
    if contract["source"] == "openspec":
        try:
            openspec.validate(p, name)
        except state.StateError as exc:
            problems.append(f"openspec validate --strict failed: {' '.join(str(exc).splitlines())}")
        proposal = change / "proposal.md"
        if proposal.is_file():
            for line in proposal.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("Class:") and not re.fullmatch(
                    r"Class:\s*(XS|S|M|L)\s+\(\s*\S.*?,\s*see\s+[^\s()]+\)", line.strip()
                ):
                    problems.append("proposal.md: expected a reason and page reference in Class: <X> (<reason>, see <page id>)")
        scenarios = openspec.scenarios(change)
        problems += openspec.overlaps(p, name)
        if "plan_hash" in contract and (
            contract["plan_hash"] != openspec.plan_hash(change)
            or contract["tasks"] != openspec.tasks(change / "tasks.md")
            or contract["scenarios"] != scenarios
        ):
            problems.append(f"contract differs from OpenSpec, run uf contract {name}")
        for spec in sorted(change.glob("specs/*/spec.md")):
            if (p.root / "openspec/specs" / spec.parent.name / "spec.md").is_file():
                continue
            purpose = PURPOSE.search(spec.read_text(encoding="utf-8"))
            if not purpose or len(purpose[1].strip()) < 50:
                problems.append(f"{spec.relative_to(change)}: new capability needs ## Purpose of 50+ characters")

    mode = config.mode(config.load(p.state), "ponytail")
    if mode != "off":
        result = modules.evaluate(modules.discover(p.state)["ponytail"], mode, lambda: ponytail.check(change),
                                  modules.report_path(p.state, name))
        if result:
            problems.append(result["reason"])

    tests = []
    for task in contract["tasks"]:
        for key in ("files", "tests"):
            if not any(value.strip() for value in task[key]):
                problems.append(f"task {task['id']} has no {key.title()}")
        tests.append(", ".join(task["tests"]))
    for scenario in scenarios:
        if not any(scenario["name"] in test for test in tests):
            state.record_catch(p.state, "lint", "unchecked_scenarios")
            problems.append(f'{scenario["source"]}: scenario "{scenario["name"]}" is not named in any task\'s Tests')

    if result := b1.evaluate(p, name, contract, "plan"):
        problems.append(f"{result['action']}: {result['reason']}")
    if result := b5.evaluate(p, name, contract, "plan"):
        problems.append(result["reason"])
    if result := b8.evaluate(p, name, contract):
        if result["verdict"] == "fail":
            problems.append(f"{result['action']}: {result['reason']}")
        else:
            print(f"{name}: {result['reason']}", file=sys.stderr)
    # ponytail: an OpenSpec change without a Class line keeps the legacy XS default and is not floor-checked
    proposal = change / "proposal.md"
    declared = contract["source"] != "openspec" or proposal.is_file() and any(
        line.strip().startswith("Class:") for line in proposal.read_text(encoding="utf-8").splitlines())
    if declared and (problem := size.below_floor(p.root, contract)):
        problems.append(problem)
    cls, _ = size.classify(p.root, model.files(contract))
    if cls in ("M", "L") and not (change / "delta.html").is_file():
        problems.append(f"class {cls}: delta.html is missing")
    return problems


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change", nargs="?")


def run(args: argparse.Namespace) -> int:
    p = cli.find_project(args)
    if p is None:
        return 2
    changes = p.state / "changes"
    if args.change is None:
        names = {d.name for d in (p.root / "openspec/changes").glob("*") if d.is_dir() and d.name != "archive"}
        names.update(path.parent.name for path in changes.glob("*/contract.json") if path.parent.name != "archive")
    else:
        names = {args.change}
    failed = False
    for name in sorted(names):
        try:
            if args.change is None and (changes / name / "contract.json").is_file() and approval.check(p.state, name) is None:
                continue
            problems = lint(p, name, cli.plan(p, name))
        except (OSError, ValueError) as exc:
            problems = str(exc).splitlines()
        for problem in problems:
            print(f"{name}: {problem}", file=sys.stderr)
            failed = True
    return int(failed)


def add_archive(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("change")


def run_archive(args: argparse.Namespace) -> int:
    p = cli.find_project(args)
    if p is None:
        return 2
    try:
        missing = openspec.archive(p, args.change)
    except (OSError, state.StateError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    for line in missing:
        print(f"{args.change}: {line}", file=sys.stderr)
    if not missing:
        print(f"{args.change}: archived; every scenario is in the live spec")
    return int(bool(missing))
