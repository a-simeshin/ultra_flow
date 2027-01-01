"""Added and modified line numbers of a git diff, per repository-relative path."""

import ast
import os
import subprocess


def added_lines(repo, base, head="HEAD", paths=None) -> dict[str, list[int]]:
    revision = base if head is None else f"{base}...{head}"
    patch = subprocess.check_output([
        "git", "-c", "core.quotePath=true", "diff", "--unified=0", "--no-color",
        "--no-ext-diff", "--no-textconv", "--find-renames", "--dst-prefix=b/",
        "--end-of-options", revision, "--", *(paths or ()),
    ], cwd=repo)
    result = {}
    path = None
    for line in patch.split(b"\n"):
        if line.startswith(b"diff --git "):
            path = None
        elif path is None and line.startswith(b"+++ "):
            name = line[4:].split(b"\t")[0]
            if name.startswith(b'"'):
                name = ast.literal_eval("b" + name.decode("ascii"))
            path = os.fsdecode(name.removeprefix(b"b/"))
        elif path is not None and line.startswith(b"@@ "):
            start, _, count = line.split()[2][1:].partition(b",")
            first, size = int(start), int(count or 1)
            if size:
                result.setdefault(path, []).extend(range(first, first + size))
    return result


def untracked_files(repo) -> set[str]:
    out = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=repo)
    # a trailing slash is a nested repository or worktree (Workflow agents under .claude/worktrees/), not a file
    return {os.fsdecode(f) for f in out.split(b"\0") if f and not f.endswith(b"/")}


def working_lines(repo, base):
    """Added lines of the working tree; an untracked file maps to None (its entire contents)."""
    added = added_lines(repo, base, None)
    for path in untracked_files(repo):
        added.setdefault(path, None)
    return added
