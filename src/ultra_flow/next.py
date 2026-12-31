"""Render the final action for a change without advancing it."""

from collections.abc import Iterable
from pathlib import Path

from ultra_flow import approval, config, journal
from ultra_flow.project import Project

CI_MINUTES = 8
MESSAGES = {
    "en": {
        "heading": "**Next**\nworking in `{root}`",
        "start": "Type `Start a new change` in chat to begin planning.",
        "choose": "Run `uf next {change}` to see the next step for {change}.",
        "pending": (
            "Type `approve {nonce}` or `/ultra_flow:approve {change}` to approve {change} and let me start building.\n"
            "Reply with remarks instead and I will revise the plan before requesting approval again."
        ),
        "wait": "Wait for CI on {change}, about {minutes} minutes (first guess). I will watch it and report back.",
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


def render(project: Project, change: str | None = None, files: Iterable[str | Path] = ()) -> str:
    language = config.load(project.state).get("language.chat", ("en", None))[0]
    messages = MESSAGES.get(str(language), MESSAGES["en"])
    heading = messages["heading"].format(root=project.root)
    if change is None:
        changes = journal.open_changes(project.state)
        if not changes:
            return f"{heading}\n{messages['start']}"
        if len(changes) > 1:
            return "\n".join([heading, *(messages["choose"].format(change=c) for c in changes)])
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
        action = messages["wait"].format(change=change, minutes=CI_MINUTES)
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
    return f"{heading}\n{action}"
