import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow.principles import b11
from ultra_flow.project import Project

PROJECTS = Path(__file__).parent / "fixtures/projects"
CONFLICTS = {
    "java": ("config/checkstyle/checkstyle.xml", "MissingJavadocMethod", "JavadocType", "pom.xml", "-Xdoclint", "-Werror"),
    "rust": ("src/lib.rs", "deny(missing_docs)", "clippy::missing_docs_in_private_items"),
    "go": (".golangci.yml", "revive", "exported"),
    "python": ("pyproject.toml", "D103"),
    "js": ("eslint.config.js", "jsdoc/require-jsdoc"),
}


def hashes(root):
    return {p: hashlib.sha256(p.read_bytes()).digest() for p in root.rglob("*") if p.is_file()}


def run_doctor(root, setting='enabled = true\nmode = "block"'):
    state = root / ".ultra_flow"
    state.mkdir()
    (state / "principles.toml").write_text(
        "[principles.A5]\nenabled = false\n[principles.A1]\nenabled = false\n[principles.A2]\nenabled = false\n[principles.A3]\nenabled = false\n[principles.A6]\nenabled = false\n[principles.B11]\n" + setting
    )
    before = hashes(root)
    output = subprocess.check_output(["uf", "doctor", "-C", root, "--json"], text=True)
    assert hashes(root) == before
    return [row for row in json.loads(output)["checks"] if row["id"] == "b11-linters"]


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.delenv("ULTRA_FLOW", raising=False)


@pytest.mark.parametrize("language", CONFLICTS)
@pytest.mark.parametrize("clean", [False, True])
def test_conflicts(tmp_path, language, clean):
    name = f"b11-conflict-{language}" + ("-clean" if clean else "")
    root = shutil.copytree(PROJECTS / name, tmp_path / "project")
    row, = run_doctor(root)
    warning = b11.published_library_warning(Project(root, root / ".ultra_flow"))
    if clean:
        assert row["status"] == "ok"
        assert warning is None
    else:
        assert row["status"] == "warn"
        assert all(token in row["detail"] for token in CONFLICTS[language])
        assert "B11" in row["fix"] and len(row["fix"].splitlines()) == 1
        assert "signatures only" in warning and len(warning.splitlines()) == 1


@pytest.mark.parametrize("setting", ["enabled = false", 'enabled = true\nmode = "off"'])
def test_disabled(tmp_path, setting):
    (tmp_path / "ruff.toml").write_text("invalid TOML")
    assert not run_doctor(tmp_path, setting)


@pytest.mark.parametrize(("select", "ignore", "warn"), [
    ("D", "", True), ("D1", "", True), ("ALL", "D103", True), ("D103", "D103", False),
    ("ALL", "D", False), ("D2", "", False),
])
def test_ruff(tmp_path, select, ignore, warn):
    (tmp_path / "ruff.toml").write_text(f'[lint]\nselect = ["{select}"]\nignore = {[ignore] if ignore else []}')
    row, = run_doctor(tmp_path)
    assert row["status"] == ("warn" if warn else "ok")


def test_publish_workflow(tmp_path):
    project = Project(tmp_path, tmp_path / ".ultra_flow")
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "release.yml").write_text("steps:\n  - uses: pypa/gh-action-pypi-publish@release/v1")
    assert b11.published_library_warning(project) is None
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "sample"')
    assert b11.published_library_warning(project)


@pytest.mark.parametrize(("file", "content", "expected"), [
    ("build.gradle", "options.compilerArgs += ['-Xdoclint', '-Werror']", "warn"),
    ("pom.xml", "<arg>-Xdoclint:all</arg>", "ok"),
    ("Cargo.toml", '[lints.clippy]\nmissing_docs_in_private_items = "deny"', "warn"),
    (".golangci.yml", "linters-settings:\n  revive:\n    rules:\n      - name: exported", "ok"),
    (".golangci.yaml", "linters:\n  enable:\n    - revive\nlinters-settings:\n  revive:\n    rules:\n      - name: exported", "warn"),
    (".golangci.json", '{"linters":{"enable":["revive"],"settings":{"revive":{"rules":[{"name":"exported"}]}}}}', "warn"),
    (".eslintrc.json", '{"rules":{"jsdoc/require-jsdoc":0}}', "ok"),
])
def test_rule_settings(tmp_path, file, content, expected):
    (tmp_path / file).write_text(content)
    row, = run_doctor(tmp_path)
    assert row["status"] == expected
