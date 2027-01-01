"""uf never edits what other frameworks and the team own, and never runs destructive git (backlog: conflict rows 10, 11)."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TREES = [ROOT / "src", ROOT / "flow"]  # src/ includes src/ultra_flow/adapters/
FORBIDDEN = {
    "statusLine": r"statusLine",
    "permissions.allow": r"permissions",
    "git hooks": r"\.git[/\\]+hooks|hooksPath",
    "reset --hard": r"reset\W+--hard",
    "checkout .": r"checkout\W+\.(?![\w/])",
    "restore .": r"restore\W+\.(?![\w/])",
    "clean": r"\bgit\W+clean\b|[\"']clean[\"']",
    "branch -D": r"branch\W+-D\b",
}
# Reading the rules file is fine; every other mention of the instruction files must be reviewed here.
RULE_FILES = re.compile(r"\b(CLAUDE|AGENTS)\.md\b")
READERS = {"src/ultra_flow/hooks/gates.py"}


def files():
    for tree in TREES:
        for path in sorted(tree.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                text = path.read_text(encoding="utf-8", errors="replace")
                if path.parent == ROOT / "src/ultra_flow/coexist" and path.suffix == ".toml":
                    # Guard names and marker targets describe foreign behavior. Still scan version commands.
                    descriptor = tomllib.loads(text)
                    descriptor.pop("git_guards", None)
                    for block in descriptor.get("marker_block", []):
                        block.pop("file", None)
                    text = str(descriptor)
                yield path.relative_to(ROOT).as_posix(), text


def test_uf_never_writes_foreign_settings_or_runs_destructive_git():
    hits = [f"{name}:{n}: {label}" for name, text in files() for n, line in enumerate(text.splitlines(), 1)
            for label, pattern in FORBIDDEN.items() if re.search(pattern, line)]
    assert hits == []


def test_instruction_files_are_only_read():
    hits = {name for name, text in files() if RULE_FILES.search(text)}
    assert hits <= READERS, f"review these mentions of CLAUDE.md or AGENTS.md: {sorted(hits - READERS)}"
