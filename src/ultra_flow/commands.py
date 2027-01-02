"""Every uf command but the hook fast path (see cli.py)."""

import argparse
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path

from ultra_flow import (
    __version__,
    approval_cli,
    baseline,
    coexist,
    config_cli,
    context,
    docs,
    doctor,
    done,
    exec_tier,
    failures,
    formatting,
    help_cli,
    infra,
    init,
    install,
    knowledge_setup,
    lifecycle,
    locate,
    lock,
    packs,
    plan_exec,
    ponytail,
    profile_cli,
    release,
    render,
    revert,
    runtimes,
    scaffold,
    slot_cli,
    sources,
    stacks,
    status_cli,
    task_done,
    tracker,
    update,
)
from ultra_flow.contract import cli as contract_cli
from ultra_flow.gates import lint, review, scope, size
from ultra_flow.modules import cli as modules_cli
from ultra_flow.principles import cli as principles_cli

# name -> (help, add_arguments, run). Later commands register here in one line.
COMMANDS: dict[str, tuple[str, Callable[[argparse.ArgumentParser], None], Callable[[argparse.Namespace], int]]] = {}


def _runtimes_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("action", nargs="?", choices=["validate"], help="validate: check every descriptor's E7 facts")
    p.add_argument("--dir", type=Path, default=None, help=argparse.SUPPRESS)
    p.add_argument("--json", action="store_true")


def _runtimes(args: argparse.Namespace) -> int:
    if args.action == "validate":
        found = runtimes.validate_dir(args.dir)
        for name, problems in found.items():
            print(f"{name}: " + ("ok" if not problems else "\n  ".join(["", *problems])))
        return 1 if any(found.values()) else 0
    rows = [{"id": d["id"], "tested": d["tested"], "dialect": d["dialect"]} for d in runtimes.load_all().values()]
    print(json.dumps(rows, indent=1) if args.json else "\n".join(f"{r['id']}\t{r['tested']}\t{r['dialect']}" for r in rows))
    return 0


def _tracker_args(p: argparse.ArgumentParser) -> None:
    detect = p.add_subparsers(required=True).add_parser("detect")
    detect.add_argument("-C", dest="project", metavar="PATH", default=argparse.SUPPRESS)


def _tracker(args: argparse.Namespace) -> int:
    print(tracker.detect(Path(args.project).resolve()))
    return 0


def _ci_args(p: argparse.ArgumentParser) -> None:
    template = p.add_subparsers(required=True).add_parser("template")
    template.add_argument("name", choices=["pr"])


def _ci(args: argparse.Namespace) -> int:
    path = Path(__file__).with_name("templates") / "pull_request_template.md"
    print(path.read_text(encoding="utf-8"), end="")
    return 0


def _hook_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("runtime")
    p.add_argument("event")


def _hook(args: argparse.Namespace) -> int:
    from ultra_flow.hooks import fast

    return fast.main(args.runtime, args.event)


COMMANDS["init"] = ("propose project settings for approval", init.add, init.run)
COMMANDS["install"] = ("install a runtime adapter", install.add, install.run)
COMMANDS["knowledge"] = ("detect knowledge sources for setup", knowledge_setup.add, knowledge_setup.run)
COMMANDS["context"] = ("select OKF pages by task tags", context.add, context.run)
COMMANDS["ci"] = ("print CI templates", _ci_args, _ci)
COMMANDS["hook"] = ("run a runtime hook: native event JSON on stdin", _hook_args, _hook)
COMMANDS["change"] = ("change helpers: uf change name <slug>", contract_cli.add_name, contract_cli.change_name)
COMMANDS["contract"] = ("convert an OpenSpec change, show or check its contract", contract_cli.add_contract, contract_cli.contract)
COMMANDS["debt"] = ("list shortcuts in open and archived changes", lambda p: None, ponytail.debt)
COMMANDS["lint"] = ("check changes before approval", lint.add, lint.run)
COMMANDS["archive"] = ("archive one OpenSpec change and check its scenarios reached the live spec", lint.add_archive, lint.run_archive)
COMMANDS["format"] = ("format changed files using project commands", formatting.add, formatting.run)
COMMANDS["scope"] = ("check the working tree against a change after a builder returns", scope.add, scope.run)
COMMANDS["size"] = ("classify a change from its planned files", size.add, size.run)
COMMANDS["class"] = ("the class floor of a change and its signals", size.add, size.run)
COMMANDS["bug"] = ("draft an issue for a uf internal error; uf sends nothing", failures.add_bug, failures.bug)
COMMANDS["principles"] = ("list principles and their enforcement modes", principles_cli.add, principles_cli.run)
COMMANDS["exec-tier"] = ("print the execution tier and parallel flag of an approved change on a runtime", exec_tier.add, exec_tier.run)
COMMANDS["task-start"] = ("check that a task branch starts at its base before the builder writes", task_done.add_start, task_done.run_start)
COMMANDS["task-done"] = ("check a task's artifact: base, commits, Files, clean tree, tests", task_done.add, task_done.run)
COMMANDS["plan-exec"] = ("print the engine-neutral execution plan of an approved change", plan_exec.add, plan_exec.run)
COMMANDS["release"] = ("check that every manifest carries the package version", release.add, release.run)
COMMANDS["build-adapters"] = ("render flow/ into src/ultra_flow/adapters/", render.add, render.run)
COMMANDS["slot"] = ("show or list prompt slots", slot_cli.add, slot_cli.run)
COMMANDS["locate"] = ("find repositories by name or origin", locate.add_locate, locate.locate)
COMMANDS["use"] = ("activate a project for a session", locate.add_use, locate.use)
COMMANDS["next"] = ("show the next action for a change", status_cli.add_next, status_cli.next_step)
COMMANDS["status"] = ("show open changes with state and last event", status_cli.add_status, status_cli.status)
COMMANDS["task"] = ("record a task start or result in the change journal", status_cli.add_task, status_cli.task)
COMMANDS["revert"] = ("revert a merged change on a new branch", revert.add, revert.run)
COMMANDS["park"] = ("park a change: keep its branches, free its clean worktrees", lifecycle.add, lifecycle.run_park)
COMMANDS["resume"] = ("resume a parked change", lifecycle.add, lifecycle.run_resume)
COMMANDS["cancel"] = ("cancel a change and archive it; uf never discards unmerged work", lifecycle.add_cancel, lifecycle.run_cancel)
COMMANDS["pack"] = ("add, list, remove or export packs", packs.add, packs.run)
COMMANDS["lock"] = ("pin uf and its dependencies by wheel sha256 in uf.lock", lock.add, lock.run)
COMMANDS["modules"] = ("list modules with mode, events and source", modules_cli.add, modules_cli.run)
def _module_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("action", choices=["run", "test"])
    p.add_argument("id")


def _module(args: argparse.Namespace) -> int:
    from ultra_flow.modules import builtins, testing

    if args.action == "run":
        return builtins.main(args.id)
    from ultra_flow import modules, project, wait

    p = project.find(Path(args.project))
    try:
        m = modules.discover(p.state if p else None).get(args.id)
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if m is None:
        print(f"uf: no module {args.id!r}", file=sys.stderr)
        return 1
    if p is None:
        problems = testing.run(m)
    else:
        cls, _ = size.classify(m.path.parent, list(m.fixtures))
        with wait.timed("module_test", cls, state_dir=p.state):
            problems = testing.run(m)
        testing.record(p.state, m, not problems)
    print("\n".join(f"uf: {x}" for x in problems) if problems else f"{args.id}: fail and pass fixtures give the expected verdicts")
    return int(bool(problems))


COMMANDS["help"] = ("search the bundled documentation offline", help_cli.add, help_cli.run)
COMMANDS["module"] = ("run a built-in module, or test a module on its fixtures", _module_args, _module)
COMMANDS["new"] = ("scaffold a module, profile or stack with a failing and a passing example", scaffold.add, scaffold.run)
COMMANDS["approve"] = ("request or record approval of a change", approval_cli.add_approve, approval_cli.approve)
COMMANDS["baseline"] = ("snapshot check.full failures at a base SHA: known failures and flaky tests", baseline.add, baseline.run)
COMMANDS["done"] = ("mark a change done; with B9 on, only when CI on its branch is green", done.add, done.run)
COMMANDS["review"] = ("record plan review verdicts or show their aggregate", review.add, review.run)
COMMANDS["check"] = ("exit 0 when a change is approved and unchanged", approval_cli.add_check, approval_cli.check)
COMMANDS["install-route"] = ("print installation commands for the selected sources", lambda p: None, sources.run)
COMMANDS["infra"] = ("report a plan and its blast radius", infra.add, infra.run)
COMMANDS["profile"] = ("setup interview answers, and discipline profiles: detect, list, show <name>, for <file>", profile_cli.add, profile_cli.run)
COMMANDS["update"] = ("update uf within the team version range", update.add, update.run)
COMMANDS["config"] = ("show layered settings and where each value comes from", config_cli.add, config_cli.run)
COMMANDS["doctor"] = ("check project readiness or diagnose hook performance", doctor.add, doctor.run)
COMMANDS["coexist"] = ("validate coexistence descriptors or detect other frameworks", coexist.add, coexist.run)
COMMANDS["tracker"] = ("detect the project issue tracker", _tracker_args, _tracker)
COMMANDS["stack"] = ("detect stacks, resolve commands, validate manifests or print their reference", stacks.add, stacks.run)
COMMANDS["docs"] = ("generate or check the reference documentation", docs.add, docs.run)
COMMANDS["runtimes"] = ("list runtime descriptors", _runtimes_args, _runtimes)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="uf")
    p.add_argument("--version", action="version", version=f"uf {__version__}")
    p.add_argument("-C", dest="project", metavar="PATH", default=".", help="act on this project (default: current directory)")
    sub = p.add_subparsers(dest="command")
    for name, (help_, add, _) in COMMANDS.items():
        add(sub.add_parser(name, help=help_))
    return p


def _recover_b3(root: Path) -> None:
    from ultra_flow import project
    from ultra_flow.gates import b3

    p = project.find(root)
    if p is not None and (p.state / b3.RUNS).is_dir():
        for line in b3.recover(p):
            print(line, file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if not os.path.isdir(args.project):
        print(f"uf: no such directory: {args.project}", file=sys.stderr)
        return 2
    if not args.command:
        parser().print_help()
        return 0
    if args.command not in ("help", "hook", "init", "install"):
        _recover_b3(Path(args.project))
    if args.command not in ("help", "update", "hook", "init", "doctor", "install-route", "install") and sys.stdin.isatty() and sys.stdout.isatty():
        update.check(Path(args.project))
    return COMMANDS[args.command][2](args)


if __name__ == "__main__":
    sys.exit(main())
