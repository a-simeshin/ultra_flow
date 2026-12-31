"""Render the final action for a change without advancing it."""

from collections.abc import Iterable
from pathlib import Path

from ultra_flow import approval, config, journal, state, wait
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
        "building": "Nothing needed. I continue with task {task} of {tasks} for {change}.",
        "fail": "Nothing needed. I will fix the failure in task {task} for {change}.",
        "verifying": "Nothing needed. I continue with verification for {change}.",
        "parked": "Type `Resume {change}` in chat to continue the parked change.",
        "done": "Nothing needed. {change} is complete.",
        "cancelled": "Nothing needed. {change} was cancelled.",
    }
}


def render(project: Project, change: str | None = None, files: Iterable[str | Path] = (), *, runtime: str = "claude-code") -> str:
    return describe(project, change, files, runtime=runtime)["next"]


def describe(project: Project, change: str | None = None, files: Iterable[str | Path] = (), *, runtime: str = "claude-code") -> dict:
    estimate = None
    language = config.load(project.state).get("language.chat", ("en", None))[0]
    messages = MESSAGES.get(str(language), MESSAGES["en"])
    heading = messages["heading"].format(root=project.root)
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
    request = approval.read(project.state, change) or {}
    stage = status["state"]
    if request.get("status") == "pending" and request.get("hash") and request["hash"] != approval.approval_hash(project.state, change)[0]:
        action = messages["grooming"].format(change=change)
    elif request.get("status") == "pending":
        action = messages["pending"].format(change=change, nonce=request["nonce"])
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
    elif last.get("event") == "task_result":
        if last["result"] == "fail":
            action = messages["fail"].format(change=change, task=last["task"])
        else:
            step = "verifying" if status["task"] == status["tasks"] else "approved"
            action = messages[step].format(change=change)
    else:
        action = messages[stage].format(**status)
    return {"next": f"{heading}\n{action}", "estimate": estimate}
