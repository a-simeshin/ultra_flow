"""Issue operations. A disabled tracker or a backend failure returns None."""

import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, urlparse

from ultra_flow import config, forge, modules
from ultra_flow.modules import protocol
from ultra_flow.project import STATE, Project, find
from ultra_flow.tracker.issue import normalize
from ultra_flow.tracker.local import Local


def _remote_url(remote: str):
    return urlparse(remote if "://" in remote else "ssh://" + remote.replace(":", "/", 1))


def detect(root: Path) -> str:
    """Setup can run before a project has uf state. Prefer the team's explicit choice."""
    guide = root / "docs/agents/issue-tracker.md"
    if guide.is_file():
        match = re.search(r"^# Issue tracker:[ \t]*(.+)$", guide.read_text(encoding="utf-8"), re.IGNORECASE | re.MULTILINE)
        if match:
            name = match[1].strip().lower()
            return "local" if name == "local markdown" else name
    try:
        result = forge._run(["git", "remote", "-v"], Project(root, root / STATE))
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if result.returncode:
        return "unknown"
    fallback = "unknown"
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) < 2 or ":" not in fields[1]:
            continue
        try:
            host = _remote_url(fields[1]).hostname or ""
        except ValueError:
            continue
        kind = host.split(".")[0]
        if kind in ("github", "gitlab"):
            if fields[0] == "origin":
                return kind
            if fallback == "unknown":
                fallback = kind
    return fallback


class GitHub:
    def __init__(self, project: Project):
        self.project = project
        remote = forge._git(project, "remote", "get-url", "origin")
        url = _remote_url(remote)
        repo = url.path.strip("/").removesuffix(".git")
        if not url.hostname or len(repo.split("/")) != 2 or not all(repo.split("/")):
            raise ValueError("cannot determine GitHub repository from origin")
        self.repo = repo if url.hostname == "github.com" else f"{url.hostname}/{repo}"

    def _issue(self, *args: str, body: str | None = None) -> str:
        # A body goes through stdin: a .cmd shim on Windows cuts an argument at its first newline.
        extra = [] if body is None else ["--body-file", "-"]
        result = forge._run(["gh", "issue", *args, *extra, "--repo", self.repo], self.project, body)
        if result.returncode:
            raise ValueError(result.stderr.strip() or f"gh issue {args[0]} exited {result.returncode}")
        return result.stdout.strip()

    def read(self, issue):
        mapping = self.project.root / "docs/agents/triage-labels.md"
        mapped = mapping.is_file()
        fields = "body,comments,labels" if mapped else "body,comments"
        data = json.loads(self._issue("view", str(issue), "--json", fields))
        return normalize(self.project.root, data)

    def create(self, title, body):
        return self._issue("create", "--title", title, body=body)

    def link_blocking(self, a, b):
        # gh 2.86 has no issue dependency command or edit flag.
        body = self.read(b)["body"]
        line = f"Blocked by #{a}"
        if line not in body.splitlines():
            return self._issue("edit", str(b), body=body + ("\n\n" if body else "") + line)
        return ""

    def comment(self, issue, text):
        return self._issue("comment", str(issue), body=text)

    def set_status(self, issue, status):
        labels = json.loads(self._issue("view", str(issue), "--json", "labels"))["labels"]
        target = "status:" + status.removeprefix("status:")
        previous = [label["name"] for label in labels if label["name"].startswith("status:")]
        args = [] if target in previous else ["--add-label", target]
        for name in previous:
            if name != target:
                args.extend(["--remove-label", name])
        return self._issue("edit", str(issue), *args) if args else ""

    def close(self, issue):
        return self._issue("close", str(issue))


class GitLab:
    def __init__(self, project: Project):
        self.project = project
        self.remote = forge._git(project, "remote", "get-url", "origin")
        url = _remote_url(self.remote)
        self.repo = url.path.strip("/").removesuffix(".git")
        if not url.hostname or "/" not in self.repo:
            raise ValueError("cannot determine GitLab repository from origin")
        self.host = url.hostname

    def _run(self, *args, body=None):
        result = forge._run(["glab", *args], self.project, body)
        if result.returncode:
            raise ValueError(result.stderr.strip() or f"glab {args[0]} exited {result.returncode}")
        return result.stdout.strip()

    def _issue(self, *args, body=None):
        return self._run("issue", *args, "--repo", self.remote, body=body)

    def _api(self, issue, resource, *args):
        path = f"projects/{quote(self.repo, safe='')}/issues/{int(issue)}/{resource}"
        return self._run("api", path, "--hostname", self.host, *args)

    def _view(self, issue):
        return json.loads(self._issue("view", str(issue), "--output", "json"))

    def read(self, issue):
        data = self._view(issue)
        notes = json.loads(self._api(issue, "notes", "--method", "GET", "--raw-field", "order_by=created_at",
                                     "--raw-field", "sort=asc", "--paginate"))
        links = json.loads(self._api(issue, "links", "--paginate"))
        result = {
            "body": data["description"] or "",
            "comments": [note for note in notes if not note.get("system")],
            "blockers": [link["iid"] for link in links if link["link_type"] == "is_blocked_by"],
        }
        if (self.project.root / "docs/agents/triage-labels.md").is_file():
            result["labels"] = [{"name": name} for name in data["labels"]]
        return normalize(self.project.root, result)

    def create(self, title, body):
        return self._issue("create", "--title", title, "--description-file", "-", "--yes", body=body)

    def link_blocking(self, a, b):
        return self._api(a, "links", "--method", "POST", "--raw-field", f"target_project_id={self.repo}",
                         "--field", f"target_issue_iid={int(b)}", "--raw-field", "link_type=blocks")

    def comment(self, issue, text):
        return self._issue("note", str(issue), body=text)

    def set_status(self, issue, status):
        labels = self._view(issue)["labels"]
        target = "status:" + status.removeprefix("status:")
        args = [] if target in labels else ["--label", target]
        for name in labels:
            if name.startswith("status:") and name != target:
                args.extend(["--unlabel", name])
        return self._issue("update", str(issue), *args) if args else ""

    def close(self, issue):
        return self._issue("close", str(issue))


ADAPTERS = {"github": GitHub, "gitlab": GitLab, "local": Local}


def _call(project: Project, operation: str, *args):
    cfg = config.load(project.state)
    if config.mode(cfg, "tracker") == "off":
        return None
    try:
        if "tracker.kind" in cfg:
            kind = cfg["tracker.kind"][0]
        elif "tracker.local.dir" in cfg:
            kind = "local"
        elif "forge.kind" not in cfg and (project.root / "docs/agents/issue-tracker.md").is_file():
            kind = detect(project.root)
        else:
            kind = forge.kind(project)
        if kind not in ADAPTERS:
            raise ValueError(f"unsupported tracker forge: {kind}")
        backend = ADAPTERS[kind](project)
        return getattr(backend, operation)(*args)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError) as exc:
        report = modules.report_path(project.state, "project")
        try:
            protocol._broken(modules.discover(project.state)["tracker"], f"{operation}: {exc}", report)
        except OSError as error:
            print(f"uf: tracker {operation} failed ({exc}), cannot write report: {error}", file=sys.stderr)
        return None


def read(project: Project, issue):
    """Return the raw issue with its contract, blocker numbers and any mapped triage roles."""
    return _call(project, "read", issue)


def create(project: Project, title: str, body: str):
    """Return the URL or local path of the new issue."""
    return _call(project, "create", title, body)


def link_blocking(project: Project, a, b):
    """Record that issue a blocks issue b."""
    return _call(project, "link_blocking", a, b)


def comment(project: Project, issue, text: str):
    return _call(project, "comment", issue, text)


def set_status(project: Project, issue, status: str):
    return _call(project, "set_status", issue, status)


def close(project: Project, issue):
    return _call(project, "close", issue)


def run(req: dict) -> dict:
    """Only explicit operations have side effects. No lifecycle mapping is implied."""
    operation = req.get("operation")
    if operation is None or req["mode"] == "off":
        return {"verdict": "pass"}
    if operation not in ("read", "create", "link_blocking", "comment", "set_status", "close"):
        return {"verdict": "fail", "reason": f"Unknown tracker operation: {operation}"}
    project = find(Path(req["project"]))
    if not project:
        return {"verdict": "fail", "reason": "No uf project for tracker operation"}
    return {"verdict": "pass", "result": _call(project, operation, *req["args"])}
