"""Render the final action for a change without advancing it."""

import shlex
from collections.abc import Iterable
from pathlib import Path

from ultra_flow import approval, config, failures, journal, state, wait
from ultra_flow.hooks import session
from ultra_flow.lifecycle import _git
from ultra_flow.principles.config import summary
from ultra_flow.project import Project

MESSAGES = {
    "en": {
        "heading": "**Next**\nworking in `{root}`",
        "start": "Type `Start a new change` in chat to begin planning.",
        "choose": "Run `uf next {change}` to see the next step for {change}.",
        "pending": (
            "Type `approve {nonce}` or `/ultra_flow:approve {change}` to approve {change} and let me start building.\n"
            "Reply with remarks instead and I will revise the plan before requesting approval again."
        ),
        "wait": "Wait for CI on {change}{duration}. I will watch it and report back.",
        "look": "Look at [{path}]({url}) and check that the changes match the planned scope.",
        "grooming": "Run `uf approve --request {change}` to check the plan and request approval.",
        "approved": "Nothing needed. I continue with the build for {change}.",
        "building": "{change}: building, task {task} of {tasks}, last result: {result}.",
        "none": "none yet",
        "continue": "Continue with `uf task {change} {task} start`.",
        "check": "Check the completed work with `uf scope {change}`.",
        "stuck": (
            "This change is stuck. Choose one:\n"
            "1. Park it with `uf park {change}`.\n"
            "2. Edit the plan, then run `uf approve --request {change}`.\n"
            "3. Split the task into smaller tasks."
        ),
        "edits": "Uncommitted edits:\n{stat}\nKeep them or discard them yourself with `git restore --source=HEAD --staged --worktree -- {files}`.",
        "untracked": "Untracked files: {files}. Keep them or discard them manually.",
        "verifying": "Nothing needed. I continue with verification for {change}.",
        "parked": "Type `Resume {change}` in chat to continue the parked change.",
        "done": "Nothing needed. {change} is complete.",
        "cancelled": "Nothing needed. {change} was cancelled.",
        "pending_command": (
            "Run `/ultra_flow:approve {change}` to approve {change} and let me start building.\n"
            "Reply with remarks instead and I will revise the plan before requesting approval again."
        ),
        "bug": "The same uf error happened {times} times in a row: run `uf bug --error {error}` to draft an issue.",
    }
}


def _building(project: Project, status: dict, messages: dict) -> str:
    change, number = status["change"], status["task"]
    tasks = state.read_json(project.state / "changes" / change / "contract.json")["tasks"]
    result = status["last_result"]
    lines = [messages["building"].format(**status, result=result or messages["none"])]
    if status["stuck"]:
        lines.append(messages["stuck"].format(change=change))
    elif result == "pass" and number == len(tasks):
        lines.append(messages["check"].format(change=change))
    else:
        task = tasks[number if result == "pass" else number - 1]
        lines.append(messages["continue"].format(change=change, task=shlex.quote(task["id"])))

    files = tasks[number - 1].get("files", [])
    if files:
        paths = ("--", *files)
        dirty = _git(project.root, "--literal-pathspecs", "diff", "--name-only", "-z", "HEAD", *paths, check=False).stdout
        if dirty:
            stat = _git(project.root, "--literal-pathspecs", "diff", "--stat", "HEAD", *paths).stdout.rstrip()
            lines.append(messages["edits"].format(stat=stat, files=shlex.join(dirty.rstrip("\0").split("\0"))))
        new = _git(project.root, "--literal-pathspecs", "ls-files", "--others", "--exclude-standard", "-z", *paths, check=False).stdout
        if new:
            lines.append(messages["untracked"].format(files=shlex.join(new.rstrip("\0").split("\0"))))
    return "\n".join(lines)


def render(project: Project, change: str | None = None, files: Iterable[str | Path] = (), *, runtime: str = "claude-code",
           session_id: str | None = None) -> str:
    return describe(project, change, files, runtime=runtime, session_id=session_id)["next"]


def describe(project: Project, change: str | None = None, files: Iterable[str | Path] = (), *, runtime: str = "claude-code",
             session_id: str | None = None) -> dict:
    estimate = None
    language = config.load(project.state).get("language.chat", ("en", None))[0]
    messages = MESSAGES.get(str(language), MESSAGES["en"])
    root = session.read(session_id).get("project") if session_id else None
    heading = messages["heading"].format(root=root or project.root)
    from ultra_flow import (
        doctor_plan,
        health,  # health reads the hook session files through gates, which import this module
    )

    hook_health = health.read(project.state)
    heading = "\n".join([heading, *hook_health.get("lines", []), *doctor_plan.open_steps(project)])
    if error := failures.repeated(project.state):
        heading += "\n" + messages["bug"].format(times=failures.REPEATS, error=error)
    if change is None:
        changes = journal.open_changes(project.state)
        if not changes:
            return {"next": f"{heading}\n{messages['start']}", "estimate": None}
        if len(changes) > 1:
            choices = "\n".join([heading, *(messages["choose"].format(change=c) for c in changes)])
            return {"next": choices, "estimate": None}
        change = changes[0]

    status = journal.status(project.state, change)
    last = status["last_event"] or {}
    if off := sum(e.get("event") == "ultra_flow_off" for e in journal.read(project.state, change)):
        heading += f"\nWeakened guarantees: ULTRA_FLOW=off ({off} ungated writes)"
    request = approval.read(project.state, change) or {}
    stage = status["state"]
    if request.get("status") == "pending" and request.get("hash") and request["hash"] != approval.approval_hash(project.state, change)[0]:
        action = messages["grooming"].format(change=change)
    elif request.get("status") == "pending":
        heading += "\n" + summary(project.state)
        for r in request.get("review_findings", []):  # an unresolved review goes to the human with the request
            heading += f"\nUnresolved review findings from {r['model']} (cycle {r['cycle']}):\n{r['findings']}"
        key = "pending" if hook_health.get("phrase_approval", True) else "pending_command"
        action = messages[key].format(change=change, nonce=request["nonce"])
    elif last.get("event") == "verify":
        contract = state.read_json(project.state / "changes" / change / "contract.json")
        seconds, measured = wait.estimate("ci", contract.get("class", "XS"), state_dir=project.state, runtime=runtime)
        duration = ""
        if seconds is not None:
            estimate = {"seconds": seconds, "source": "history" if measured else "wait_defaults"}
            minutes = max(1, round(seconds / 60))
            duration = f", about {minutes} minute{'s' if minutes != 1 else ''}"
            if not measured:
                duration += " (first guess)"
        action = messages["wait"].format(change=change, duration=duration)
    elif paths := list(files):
        action = "\n".join(messages["look"].format(path=p, url=(project.root / p).as_uri()) for p in paths)
    elif stage == "building":
        action = _building(project, status, messages)
    else:
        action = messages[stage].format(**status)
    return {"next": f"{heading}\n{action}", "estimate": estimate}
