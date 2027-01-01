"""Numbered Markdown tickets, including Pocock's per-feature issues directories."""

import re
from pathlib import Path

from ultra_flow import config
from ultra_flow.project import Project
from ultra_flow.tracker.issue import normalize

COMMENT = "<!-- uf:comment -->"
NUMBER = re.compile(r"(\d+)-.+\.md")
STATUS = re.compile(r"^Status:[ \t]*(.*)$", re.MULTILINE)
BLOCKED = re.compile(r"^Blocked by:[ \t]*#?\d+(?:,[ \t]*#?\d+)*[ \t]*$", re.MULTILINE)


def _preamble(text):
    # A blank line can separate Pocock's title from the ticket fields.
    title = re.match(r"^# [^\n]*\n\n(?=Status:|Type:|Blocked by:)", text)
    start = title.end() if title else 0
    preamble, separator, rest = text[start:].partition("\n\n")
    return text[:start] + preamble, separator, rest


class Local:
    def __init__(self, project: Project):
        self.root = project.root
        directory = config.load(project.state).get("tracker.local.dir", (".scratch/issues",))[0]
        if not isinstance(directory, str) or not directory.strip():
            raise ValueError("expected a local issue directory")
        self.directory = (self.root / directory).resolve()
        if not self.directory.is_relative_to(self.root):
            raise ValueError("tracker.local.dir must be inside the project")

    def _files(self):
        for path in self.directory.glob("*.md"):
            if match := NUMBER.fullmatch(path.name):
                yield int(match[1]), path

    def _path(self, issue):
        if str(issue).isdigit():
            matches = [path for n, path in self._files() if n == int(issue)]
            if len(matches) != 1:
                raise ValueError(f"missing or ambiguous local issue {issue}")
            path = matches[0]
        else:
            path = self.root / Path(issue)
        if path.resolve().parent != self.directory or path.is_symlink() or not NUMBER.fullmatch(path.name):
            raise ValueError("invalid local issue path")
        return path

    def _load(self, issue):
        path = self._path(issue)
        text = path.read_text(encoding="utf-8")
        header = ""
        if text.startswith("---\n"):
            header, end, text = text[4:].partition("\n---\n")
            if not end:
                raise ValueError("unterminated issue front matter")
        return path, header, text

    def read(self, issue):
        _, header, text = self._load(issue)
        body, _, comments = text.partition("\n## Comments\n")
        preamble, _, content = _preamble(body)
        status = STATUS.search(preamble) or re.search(r"^status:[ \t]*(.*)$", header, re.MULTILINE)
        blocked = BLOCKED.search(preamble) or re.search(r"^blocked_by:.*$", header, re.MULTILINE)
        preamble = re.sub(r"^# [^\n]*(?:\n|$)", "", preamble)
        preamble = STATUS.sub("", BLOCKED.sub("", preamble)).strip()
        result = {
            "body": (preamble + "\n\n" + content).strip(),
            "comments": [{"body": part.strip()} for part in comments.split(COMMENT) if part.strip()],
            "blockers": [int(n) for n in re.findall(r"\d+", blocked[0])] if blocked else [],
            "status": status[1].strip() if status else "open",
        }
        if (self.root / "docs/agents/triage-labels.md").is_file():
            result["labels"] = [{"name": result["status"]}]
        return normalize(self.root, result)

    def create(self, title, body):
        self.directory.mkdir(parents=True, exist_ok=True)
        number = max((n for n, _ in self._files()), default=0) + 1
        slug = re.sub(r"[^\w]+", "-", title.lower()).strip("-") or "issue"
        path = self.directory / f"{number:02}-{slug}.md"
        with path.open("x", encoding="utf-8") as file:
            file.write(f"---\nstatus: open\nblocked_by: []\n---\n# {title}\nStatus: open\n\n{body}\n")
        return str(path)

    def _update(self, issue, key, value, pattern, line):
        path, header, text = self._load(issue)
        field = f"{key}: {value}"
        match = re.search(rf"^{key}:.*$", header, re.MULTILINE)
        if match:
            header = header[:match.start()] + field + header[match.end():]
        else:
            header = (header + "\n" + field).strip()
        preamble, separator, rest = _preamble(text)
        if pattern.search(preamble):
            preamble = pattern.sub(lambda _: line, preamble, count=1)
        elif STATUS.search(preamble) and key == "blocked_by":
            preamble += "\n" + line
        path.write_text(f"---\n{header}\n---\n{preamble}{separator}{rest}", encoding="utf-8")
        return ""

    def link_blocking(self, a, b):
        number = int(a) if str(a).isdigit() else int(self._path(a).name.split("-")[0])
        blockers = self.read(b)["blockers"]
        if number in blockers:
            return ""
        blockers.append(number)
        line = "Blocked by: " + ", ".join(f"{n:02}" for n in blockers)
        return self._update(b, "blocked_by", blockers, BLOCKED, line)

    def comment(self, issue, text):
        path = self._path(issue)
        heading = "" if "\n## Comments\n" in path.read_text(encoding="utf-8") else "\n## Comments\n"
        with path.open("a", encoding="utf-8") as file:
            file.write(f"{heading}\n{COMMENT}\n{text}\n")
        return ""

    def set_status(self, issue, status):
        status = status.removeprefix("status:")
        if not status.strip() or "\n" in status or "\r" in status:
            raise ValueError("expected a single status")
        return self._update(issue, "status", status, STATUS, f"Status: {status}")

    def close(self, issue):
        return self.set_status(issue, "closed")
