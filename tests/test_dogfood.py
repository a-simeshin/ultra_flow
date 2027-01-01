import subprocess
import sys
import tomllib
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "dev" / "dogfood.py"
TESTS = "def test_one():\n    assert 1\n\n\ndef test_two():\n    assert 2\n"


def _git(repo, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=repo, check=True,
                   capture_output=True)


def _repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "src" / "a.py").write_text("x = 0\n")
    (repo / "tests" / "test_a.py").write_text(TESTS)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "checkout", "-q", "-b", "work")
    return repo


def _bad_change(repo):
    body = "".join(f"v{i} = {i}\n" for i in range(201))
    (repo / "src" / "a.py").write_text("x = 0  # a comment\n" + body)
    (repo / "tests" / "test_a.py").write_text("def test_one():\n    print(1)\n    assert 1\n")
    _git(repo, "commit", "-q", "-am", "E0-01: too big")


def _run(repo, *flags):
    return subprocess.run([sys.executable, str(SCRIPT), "main", "--repo", str(repo), *flags],
                          check=False, capture_output=True, text=True)


def test_strict_fails_and_names_every_principle(tmp_path):
    repo = _repo(tmp_path)
    _bad_change(repo)
    result = _run(repo, "--strict")
    found = {p for p in ("B1", "B11", "T12", "T5") if f"::{p}:" in result.stdout}
    assert (result.returncode, found) == (1, {"B1", "B11", "T12", "T5"}), result.stdout + result.stderr


def test_warning_mode_passes_the_same_diff(tmp_path):
    repo = _repo(tmp_path)
    _bad_change(repo)
    result = _run(repo)
    assert result.returncode == 0 and "file=src/a.py,line=1::B11" in result.stdout, result.stdout + result.stderr


def test_clean_change_has_no_findings(tmp_path):
    repo = _repo(tmp_path)
    (repo / "src" / "a.py").write_text("x = 1\n")
    _git(repo, "commit", "-q", "-am", "E0-02: small")
    result = _run(repo, "--strict")
    assert "dogfood: 0 finding(s)" in result.stdout, result.stdout + result.stderr


def test_a_hanging_test_fails_with_the_timeout(tmp_path):
    (tmp_path / "test_hang.py").write_text("import threading\n\n\ndef test_hang():\n    threading.Event().wait(30)\n")
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--timeout=1",
                             str(tmp_path / "test_hang.py")], check=False, cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 1 and "Timeout" in result.stdout, result.stdout + result.stderr


def test_the_suite_sets_a_per_test_timeout():
    with (SCRIPT.parents[1] / "pyproject.toml").open("rb") as stream:
        options = tomllib.load(stream)["tool"]["pytest"]["ini_options"]
    assert options["timeout"] > 0, "T9 needs a per-test timeout"
