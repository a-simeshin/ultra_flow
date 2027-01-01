import json
import subprocess
from pathlib import Path

import pytest


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.delenv("ULTRA_FLOW", raising=False)
    root = tmp_path / "repo"
    state = root / ".ultra_flow"
    state.mkdir(parents=True)
    (state / "principles.toml").write_text('[principles.A1]\nmode = "off"\n[principles.A5]\nenabled = false\n')
    (root / ".gitignore").write_text(".ultra_flow/runs/\n")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)

    def commit(bootstrap="from pathlib import Path; Path('needed').touch()"):
        command = ["python", "-c", "from pathlib import Path; print(Path.cwd()); " + bootstrap]
        (state / "config.toml").write_text(
            (f"bootstrap = {json.dumps(command)}\n" if bootstrap else "")
            + '[[paths]]\nglob = "**"\nprofile = "software"\n'
            + '''check.fast = ["python", "-c", "open('needed').close()"]\n'''
        )
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=t@example.org",
                        "commit", "-qm", "fixture"], cwd=root, check=True)
        return root

    return commit


def check(root, code):
    result = subprocess.run(["uf", "doctor", "-C", root, "--json"], check=False, capture_output=True, text=True)
    assert result.returncode == code, (result.stdout, result.stderr)
    row = next(r for r in json.loads(result.stdout)["checks"] if r["id"] == "A6")
    assert row["status"] == ("fail" if code else "ok")
    return row["detail"]


def test_bootstrap_prepares_clone_and_removes_it(repo):
    root = repo()
    check(root, 0)
    log = next((root / ".ultra_flow/runs/commands").glob("*-bootstrap.log"))
    clone = Path(log.read_text().strip())
    assert clone.is_absolute() and not clone.exists()
    assert not (root / "needed").exists()


def test_missing_bootstrap(repo):
    detail = check(repo(""), 1)
    assert "bootstrap" in detail and "missing" in detail


def test_failed_bootstrap_keeps_log(repo):
    root = repo("raise SystemExit(3)")
    detail = check(root, 1)
    log = next((root / ".ultra_flow/runs/commands").glob("*-bootstrap.log"))
    assert "bootstrap failed" in detail and str(log.resolve()) in detail
    assert not Path(log.read_text().strip()).exists()


@pytest.mark.parametrize("local_file", [True, False])
def test_fast_failure_compared_with_working_tree(repo, local_file):
    root = repo("pass")
    if local_file:
        (root / "needed").touch()
    detail = check(root, 1)
    assert "check.fast failed" in detail
    assert ("untracked" in detail and "needed" in detail) == local_file


def test_uncommitted_config_cannot_fix_head(repo):
    root = repo("")
    path = root / ".ultra_flow/config.toml"
    path.write_text('bootstrap = "python -V"\n' + path.read_text())
    assert "bootstrap missing" in check(root, 1)
