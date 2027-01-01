import json
import subprocess
import sys

import pytest
import test_scope
from test_hook import approve, event, run

from ultra_flow import journal

repo = test_scope.repo


@pytest.fixture
def root(repo):
    root = repo / "proj"
    (root / ".ultra_flow/upper.py").write_text(
        "from pathlib import Path\n"
        "import sys\n"
        "for path in map(Path, sys.argv[1:]):\n"
        "    path.write_text(path.read_text().upper())\n"
    )
    command = [sys.executable, ".ultra_flow/upper.py", "{files}"]
    (root / ".ultra_flow/config.toml").write_text(
        '[[paths]]\nprofile = "software"\nglob = "src/**/*.txt"\n'
        f"format = {json.dumps(command)}\n"
    )
    return root


def format_changed(root, *args):
    return subprocess.run(["uf", "-C", root, "format", "--changed", *args], capture_output=True, text=True, check=False)


def test_only_changed_matching_files(root):
    new = root / "src/new file.txt"
    new.write_text("new")
    other = root / "src/other.md"
    other.write_text("other")
    result = format_changed(root)
    assert result.returncode == 0, result.stderr
    assert new.read_text() == "NEW"
    assert other.read_text() == "other"
    assert (root / "src/seed.txt").read_text() == "seed\n"


def test_base_includes_committed_changes(root):
    seed = root / "src/seed.txt"
    seed.write_text("edited")
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@e.org", "commit",
                    "--no-gpg-sign", "-qm", "edit", "--", "src/seed.txt"], cwd=root, check=True)
    assert format_changed(root, "--base", "HEAD~1").returncode == 0
    assert seed.read_text() == "EDITED"


def test_missing_formatter(tmp):
    result = format_changed(tmp / "proj")
    assert result.returncode == 0
    assert result.stdout == "A3: no formatter configured\n"


def test_builder_formats_and_logs_files(root):
    approve(root.parent)
    target = root / "src/allowed.txt"
    target.write_text("hello")
    run("claude-code", "PostToolUse", event("claude-code-S6-PostToolUse-Agent.json", root.parent))
    assert target.read_text() == "HELLO"
    assert journal.read(root / ".ultra_flow", "demo-k3f9")[-1]["formatted"] == ["src/allowed.txt"]


def test_disabled_formatter(root):
    (root / ".ultra_flow/principles.toml").write_text("[principles.A3]\nenabled = false\n")
    target = root / "src/allowed.txt"
    target.write_text("hello")
    assert format_changed(root).returncode == 0
    assert target.read_text() == "hello"


def test_failed_formatter_reports_command_log(root):
    (root / ".ultra_flow/upper.py").write_text("raise SystemExit(7)\n")
    (root / "src/allowed.txt").write_text("hello")
    result = format_changed(root)
    assert result.returncode == 1
    assert "exit 7" in result.stdout
    assert str(next((root / ".ultra_flow/runs/commands").glob("*.log"))) in result.stdout


def test_string_command_skips_deleted_files(root):
    (root / ".ultra_flow/config.toml").write_text(
        '[[paths]]\nprofile = "software"\nglob = "**"\nformat = "python .ultra_flow/upper.py {files}"\n'
    )
    (root / "src/seed.txt").unlink()
    target = root / "src/name with spaces.txt"
    target.write_text("hello")
    assert format_changed(root).returncode == 0
    assert target.read_text() == "HELLO"
