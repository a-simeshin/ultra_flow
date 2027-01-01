"""CI state of a branch through a forge adapter: GitHub (gh), GitLab (glab), Gitea (REST) or a configured command."""

import json
import os
import shlex
import shutil
import subprocess
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urlparse

from ultra_flow import config
from ultra_flow.project import Project

STATES = ("pending", "success", "failure", "none")
GITLAB = {"success": "success", "failed": "failure", "canceled": "failure", "skipped": "success", "manual": "pending"}


@dataclass
class Checks:
    state: str  # one of STATES
    details: list[dict] = field(default_factory=list)  # {name, state, url} per check
    url: str = ""


def _git(project: Project, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=project.root, capture_output=True, text=True, check=False)
    return r.stdout.strip()


def _run(argv: list[str], project: Project, stdin: str | None = None) -> subprocess.CompletedProcess:
    argv = [shutil.which(argv[0]) or argv[0], *argv[1:]]  # finds gh.cmd-style shims on Windows too
    # bytes in and out: text-mode stdin turns \n into \r\n on Windows, which would land in issue bodies
    r = subprocess.run(argv, cwd=project.root, input=None if stdin is None else stdin.encode("utf-8"),
                       capture_output=True, check=False, timeout=60)
    dec = lambda b: b.decode("utf-8", "replace").replace("\r\n", "\n")
    return subprocess.CompletedProcess(r.args, r.returncode, dec(r.stdout), dec(r.stderr))


def kind(project: Project) -> str:
    """forge.kind from the config, else guessed from the origin remote."""
    cfg = config.load(project.state)
    if cfg.get("forge.command"):
        return "command"
    if cfg.get("forge.kind"):
        return str(cfg["forge.kind"][0])
    remote = _git(project, "remote", "get-url", "origin").lower()
    return "github" if "github" in remote else "gitlab" if "gitlab" in remote else "gitea" if "gitea" in remote else "none"


def _summary(details: list[dict]) -> str:
    states = {d["state"] for d in details}
    return "none" if not details else "failure" if "failure" in states else "pending" if "pending" in states else "success"


def github(project: Project, branch: str) -> Checks:
    r = _run(["gh", "pr", "checks", branch, "--json", "name,bucket,link"], project)
    if r.returncode and not r.stdout.strip():  # no pull request for the branch
        return Checks("none")
    buckets = {"pass": "success", "skipping": "success", "fail": "failure", "cancel": "failure", "pending": "pending"}
    details = [{"name": c["name"], "state": buckets.get(c["bucket"], "pending"), "url": c.get("link", "")} for c in json.loads(r.stdout or "[]")]
    return Checks(_summary(details), details, next((d["url"] for d in details if d["url"]), ""))


def gitlab(project: Project, branch: str) -> Checks:
    r = _run(["glab", "ci", "get", "--branch", branch, "--output", "json"], project)
    if r.returncode or not r.stdout.strip():
        return Checks("none")
    pipeline = json.loads(r.stdout)
    details = [{"name": j["name"], "state": GITLAB.get(j["status"], "pending"), "url": j.get("web_url", "")} for j in pipeline.get("jobs") or []]
    return Checks(GITLAB.get(pipeline.get("status"), "pending"), details, pipeline.get("web_url", ""))


def gitea(project: Project, branch: str) -> Checks:
    remote = _git(project, "remote", "get-url", "origin")
    sha = _git(project, "rev-parse", branch)
    host, path = (urlparse(remote).netloc, urlparse(remote).path) if "://" in remote else remote.split("@")[-1].split(":", 1)
    base = str(config.load(project.state).get("forge.url", (f"https://{host.split('@')[-1]}", ""))[0]).rstrip("/")
    repo = path.strip("/").removesuffix(".git")
    request = urllib.request.Request(f"{base}/api/v1/repos/{repo}/commits/{sha}/status")
    if os.environ.get("GITEA_TOKEN"):
        request.add_header("Authorization", f"token {os.environ['GITEA_TOKEN']}")
    with urllib.request.urlopen(request, timeout=15) as response:
        data = json.loads(response.read().decode("utf-8"))
    states = {"success": "success", "warning": "success", "error": "failure", "failure": "failure", "pending": "pending"}
    details = [{"name": s.get("context", ""), "state": states.get(s.get("status"), "pending"), "url": s.get("target_url", "")}
               for s in data.get("statuses") or []]
    return Checks(states.get(data.get("state"), "pending") if details else "none", details, next((d["url"] for d in details if d["url"]), ""))


def command(project: Project, branch: str) -> Checks:
    cmd = config.load(project.state)["forge.command"][0]
    argv = cmd if isinstance(cmd, list) else shlex.split(cmd)
    r = _run([*argv, branch], project)
    data = json.loads(r.stdout or "{}")
    state = data.get("state") if data.get("state") in STATES else "pending"
    return Checks(state, data.get("details", []), data.get("url", ""))


ADAPTERS = {"github": github, "gitlab": gitlab, "gitea": gitea, "command": command}


def pr_checks(project: Project, branch: str) -> Checks:
    adapter = ADAPTERS.get(kind(project))
    return adapter(project, branch) if adapter else Checks("none")
