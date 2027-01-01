import os
import shutil
import subprocess
import textwrap

import pytest
from conftest import fake_tool

LIVE = """\
# auth Specification

## Purpose
Authentication of users with passwords and sessions for the web application.

## Requirements
### Requirement: Login
The system SHALL let a user log in with a password.

#### Scenario: Valid password
- **WHEN** the password is right
- **THEN** the user is logged in
"""


def delta(name: str) -> str:
    return LIVE.split("## Requirements\n")[1].replace("### Requirement", "## MODIFIED Requirements\n### Requirement", 1) + (
        f"\n#### Scenario: Added by {name}\n- **WHEN** change {name} applies\n- **THEN** scenario {name} exists\n")


def make(root, *names):
    (root / "openspec/specs/auth").mkdir(parents=True)
    (root / "openspec/specs/auth/spec.md").write_text(LIVE)
    (root / ".ultra_flow").mkdir(exist_ok=True)
    for name in names:
        change = root / "openspec/changes" / name
        (change / "specs/auth").mkdir(parents=True)
        (change / "proposal.md").write_text(f"## Why\nChange {name} to the login requirement for the overlap test.\n\n"
                                            f"## What Changes\n- Login gains scenario {name}\n")
        (change / "tasks.md").write_text(f"## 1. Work\n- [x] 1.1 Do {name}\n")
        (change / "specs/auth/spec.md").write_text(delta(name))


def uf(root, *args):
    return subprocess.run(["uf", "-C", str(root), *args], capture_output=True, text=True, check=False)


def openspec_version() -> str:
    binary = shutil.which("openspec")
    return subprocess.run([binary, "--version"], check=False, capture_output=True, text=True).stdout.strip() if binary else ""


# The spike records OpenSpec 2.5 behaviour; other versions (the GitVerse runner ships 1.12) take other init flags.
@pytest.mark.skipif(not openspec_version().startswith("2.5."), reason="OpenSpec 2.5 is not on PATH")
def test_spike_second_archive_keeps_the_first_changes_scenarios(tmp_path, monkeypatch):
    # OpenSpec 2.5.0: the second archive aborts ("Refresh the change spec") instead of overwriting the requirement.
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["openspec", "init", "--tools", "none", "--scope", "project", "--no-animation", "."], cwd=root,
                   capture_output=True, check=True)
    make(root, "a", "b")
    assert uf(root, "archive", "a").returncode == 0
    second = uf(root, "archive", "b")
    live = (root / "openspec/specs/auth/spec.md").read_text()
    assert "Added by a" in live
    assert second.returncode == 1 or "Added by b" in live


def test_archive_names_the_requirement_of_a_lost_scenario(tmp_path, monkeypatch):
    make(tmp_path, "a")
    binary = fake_tool(tmp_path / "bin/openspec", textwrap.dedent("""
        import shutil
        assert sys.argv[1:] == ["archive", "a", "--yes"], sys.argv
        shutil.move("openspec/changes/a", "openspec/changes/archive/a")
        print("Change 'a' archived")"""))
    monkeypatch.setenv("PATH", str(binary.parent) + os.pathsep + os.environ["PATH"])
    r = uf(tmp_path, "archive", "a")
    assert r.returncode == 1
    assert 'auth: requirement "Login" lost scenario "Added by a" in the live spec' in r.stderr
