import json
import subprocess
import sys
from pathlib import Path

import pytest

from ultra_flow import coexist

FIXTURES = Path(__file__).parent / "fixtures" / "coexist"
DESCRIPTORS = sorted(coexist.shipped().glob("*.toml")) + sorted(FIXTURES.glob("*/.ultra_flow/coexist/*.toml"))
# Each fixture directory is named after its framework. None means no version source.
TREES = {
    "example": "1.4.2",
    "superpowers": None,
    "matt-pocock-skills": None,
    "gsd-core": None,
    "openspec": None,
    "ponytail": "4.8.4",
    "impeccable": None,
    "diagram-design": None,
}


def uf(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "ultra_flow.cli", *args], check=False, capture_output=True, text=True, cwd=cwd)


@pytest.mark.parametrize("path", DESCRIPTORS, ids=lambda p: p.stem)
def test_descriptor_valid(path):
    assert coexist.validate([path])[1] == []


def test_validate_cli_rejects_unknown_key(tmp_path):
    good = FIXTURES / "example" / ".ultra_flow" / "coexist"
    assert uf("coexist", "validate", str(good)).returncode == 0
    bad = tmp_path / "typo.toml"
    bad.write_text((good / "example.toml").read_text(encoding="utf-8").replace("route_to =", "rout_to =", 1), encoding="utf-8")
    result = uf("coexist", "validate", str(bad))
    assert result.returncode == 1
    assert "lifecycle[0].rout_to: unknown key" in result.stdout
    assert "lifecycle[0].route_to: required" in result.stdout


def test_check_types_and_ranges():
    data = {"schema_version": 2, "id": "x", "name": "X", "version_range": "latest", "detect": {"dirs": "x"}}
    assert coexist.check(data) == ["detect.dirs: expected an array"]
    data["detect"] = {"version_from": {"file": "V"}}
    assert coexist.check(data) == ["schema_version: only 1 is supported", "version_range: expected a PEP 440 specifier such as >=1.0,<2",
                                   "detect.version_from: either file and regex, or command"]


@pytest.mark.parametrize("tree", TREES)
def test_detect_fixture(tree, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(FIXTURES / tree / ".claude"))
    result = uf("-C", str(FIXTURES / tree), "coexist", "detect", "--json")
    assert result.returncode == 0, result.stdout + result.stderr
    found = {f["id"]: f["version"] for f in json.loads(result.stdout)["frameworks"]}
    assert found == {tree: TREES[tree]}


def _project(tmp_path: Path, version: str) -> Path:
    import shutil

    root = tmp_path / "p"
    shutil.copytree(FIXTURES / "example", root)
    (root / ".example" / "VERSION").write_text(version, encoding="utf-8")
    return root


def test_detect_text_and_plugin_registry(tmp_path, monkeypatch):
    root = _project(tmp_path, "1.4.2")
    (root / ".example" / "VERSION").unlink()
    registry = tmp_path / "cc" / "plugins" / "installed_plugins.json"
    registry.parent.mkdir(parents=True)
    registry.write_text(json.dumps({"plugins": {"example@example-marketplace": [{"version": "1.9.0"}]}}), encoding="utf-8")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "cc"))
    result = uf("-C", str(root), "coexist", "detect")
    assert result.stdout.splitlines() == ["example 1.9.0 (inside >=1.0,<2)", "mode: owner"]


def test_doctor_warns_outside_range(tmp_path):
    root = _project(tmp_path, "2.0.1")
    subprocess.run(["git", "init", "-q", "-b", "demo", str(root)], check=True)
    result = uf("-C", str(root), "doctor")
    assert "warning: example 2.0.1 is outside >=1.0,<2: rerun the coexistence matrix" in result.stdout
    assert "name-collisions | warn | groom" in result.stdout


def test_no_command_runs_without_version_from(tmp_path):
    descriptor = {"detect": {"dirs": ["."]}, "name": "N", "version_range": ">=1"}
    assert coexist.detect(tmp_path, {"n": descriptor})[0]["version"] is None
