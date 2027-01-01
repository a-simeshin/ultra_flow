import os
import re
import subprocess
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

from ultra_flow import config, project
from ultra_flow.scan import code_lines
from ultra_flow.scan.diff import added_lines, untracked_files

TEST_DIRS = {"tests", "test", "__tests__", "testdata", "fixtures", "__snapshots__"}
TEST_FILES = ("*_test.go", "*.test.ts", "*.test.tsx", "*.test.js", "*.spec.ts", "*.spec.js",
              "test_*.py", "*_test.py", "*.snap")
LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "uv.lock", "poetry.lock", "Cargo.lock", "go.sum"}
HASH_COMMENTS = {".yaml", ".yml", ".toml", ".properties", ".ini", ".sh", ".bash", ".zsh", ".ksh", ".fish"}
GENERATED = re.compile(r"Code generated .*DO NOT EDIT\.|@generated\b")


@dataclass
class Report:
    counted: dict[str, int]
    excluded: dict[str, str]
    binary: list[str]

    @property
    def total(self) -> int:
        return sum(self.counted.values())


def is_test(path: str) -> bool:
    file = PurePosixPath(path)
    return not TEST_DIRS.isdisjoint(file.parts[:-1]) or any(fnmatchcase(file.name, g) for g in TEST_FILES)


def _exclude(path, product, globs):
    file = PurePosixPath(path)
    if is_test(path):
        return "test"
    if file.name in LOCKFILES:
        return "lockfile"
    if path.startswith(("openspec/", ".ultra_flow/changes/")):
        return "change"
    if path.startswith(".ultra_flow/"):  # uf's own state (config, principles) is not production code
        return "uf state"
    if product == "software" and (path.endswith(".md") or path.startswith("docs/")):
        return "documentation"
    if any(fnmatchcase(path, g) for g in globs):
        return "configured"


def numstat(repo, base, head):
    """Yield base path, destination path and deleted line count (None for binary files)."""
    revision = base if head is None else f"{base}...{head}"
    data = subprocess.check_output([
        "git", "diff", "--numstat", "-z", "--no-ext-diff", "--no-textconv", "--find-renames",
        "--end-of-options", revision, "--",
    ], cwd=repo)
    fields = iter(data.split(b"\0"))
    for entry in fields:
        if not entry:
            break
        _, deleted, path = entry.split(b"\t", 2)
        old, new = (path, path) if path else (next(fields), next(fields))
        yield os.fsdecode(old), os.fsdecode(new), None if deleted == b"-" else int(deleted)


def _generated(repo, head, paths):
    source = [] if head is None else [f"--source={head}"]
    data = subprocess.check_output(
        ["git", "check-attr", *source, "-z", "--stdin", "linguist-generated"],
        cwd=repo, input=b"".join(os.fsencode(p) + b"\0" for p in paths),
    )
    fields = iter(data.split(b"\0"))
    return {os.fsdecode(p) for p, _, value in zip(fields, fields, fields) if value in (b"set", b"true")}


def count(repo, base, head, principles) -> Report:
    repo = Path(repo)
    p = project.find(repo)
    product, product_globs, profile_exclude = config.product(p.state if p else None)
    globs = [*principles.get("b1", {}).get("exclude", []), *profile_exclude]
    added = added_lines(repo, base, head)
    untracked = set()
    if head is None:  # the working tree: a new file not yet staged is part of the change too
        untracked = untracked_files(repo) - set(added)
        added |= {f: None for f in untracked}
    generated = _generated(repo, head, added)
    from ultra_flow import coexist

    foreign = set(coexist.foreign(repo, list(added), base, head)) if p else set()
    report = Report({}, {}, [new for _, new, deleted in numstat(repo, base, head) if deleted is None])
    for path, numbers in added.items():
        reason = _exclude(path, product, globs) or ("foreign bookkeeping" if path in foreign else None)
        if not reason and product_globs is not None and not any(fnmatchcase(path, g) for g in product_globs):
            reason = "not product"
        if reason or path in generated:
            report.excluded[path] = reason or "generated"
            continue
        file = repo / path
        if head is None:
            data = os.fsencode(os.readlink(file)) if file.is_symlink() else file.read_bytes()
        else:
            data = subprocess.check_output(["git", "show", "--end-of-options", f"{head}:{path}", "--"], cwd=repo)
        if numbers is None and b"\0" in data:
            report.binary.append(path)
            continue
        text = data.decode("utf-8", errors="replace")
        if any(GENERATED.search(line) for line in text.split("\n", 5)[:5]):
            report.excluded[path] = "generated"
            continue
        lines = code_lines(path, text)
        if file.suffix in HASH_COMMENTS:
            lines.difference_update(i for i, line in enumerate(text.split("\n"), 1) if line.lstrip().startswith("#"))
        report.counted[path] = len(lines if numbers is None else lines.intersection(numbers))
    return report
