import socket
import subprocess
import sys

import pytest

from ultra_flow.principles.doctor import commands
from ultra_flow.project import Project
from ultra_flow.run import run_project_command


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    state = tmp_path / ".ultra_flow"
    state.mkdir()
    return Project(tmp_path, state)


def test_watchdog_kills_child_and_names_last_test(project):
    child = """
import socket, sys, time
s = socket.create_connection(('127.0.0.1', int(sys.argv[1])))
print('tests/test_flow.py::test_hangs', flush=True)
print('waiting for input', flush=True)
time.sleep(8)
"""
    parent = """
import subprocess, sys
subprocess.run([sys.executable, '-c', *sys.argv[1:]])
"""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(1)
        cmd = [sys.executable, "-c", parent, child, str(listener.getsockname()[1])]
        result = run_project_command(project, "fast", cmd, timeout=2)
        assert result.exit_code == 124
        connection, _ = listener.accept()
        with connection:
            connection.settimeout(1)
            try:
                assert connection.recv(1) == b""
            except ConnectionResetError:
                pass  # Windows may reset the socket when taskkill stops the child.
    assert "build: FAILED (timeout after 2 s)" in result.detail
    assert "tests/test_flow.py::test_hangs" in result.detail
    assert result.detail in result.log_path.read_text()


def test_doctor_uses_configured_timeout_and_partial_report(project):
    (project.state / "config.toml").write_text("""
[tests]
command_timeout_s = 1
[[paths]]
glob = "**"
profile = "software"
check.fast = ["python", "slow.py"]
check.full = ["python", "-V"]
""")
    (project.root / "slow.py").write_text("""
import time
from pathlib import Path
Path('junit.xml').write_text('<testsuite><testcase name="first"/><testcase classname="Suite" name="stuck">')
time.sleep(3)
""")
    status, detail, _ = commands(project, lambda s: s)
    assert status == "fail"
    assert "build: FAILED (timeout after 1 s)" in detail
    assert "Suite::stuck" in detail
    assert run_project_command(project, "override", [sys.executable, "-c", "import time; time.sleep(1.1)"], 5).exit_code == 0


@pytest.mark.parametrize("mode, blocked", [("block", True), ("off", False), ("warn", False)])
def test_only_new_entries_reject_checks(project, mode, blocked):
    (project.state / "principles.toml").write_text(f'[principles.T10]\nmode = "{mode}"\n')
    (project.root / "existing").mkdir()
    (project.root / "existing/old").touch()
    cmd = [sys.executable, "-c", "from pathlib import Path; Path('existing/new file').touch()"]
    result = run_project_command(project, "fast", cmd, 5)
    assert (result.exit_code != 0) == blocked
    log = result.log_path.read_text()
    assert ("existing/new file" in log) == (mode != "off")
    assert "existing/old" not in log
    assert run_project_command(project, "again", cmd, 5).exit_code == 0
