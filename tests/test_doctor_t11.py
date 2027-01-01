import json

import pytest

from ultra_flow.principles.doctor import readiness

POM = """<project xmlns="http://maven.apache.org/POM/4.0.0"><dependencies><dependency>
<groupId>com.tngtech.archunit</groupId><artifactId>archunit-junit5</artifactId>
<scope>test</scope></dependency></dependencies></project>"""


def doctor(root, capsys, selection='mode = "block"'):
    state = root / ".ultra_flow"
    state.mkdir()
    (state / "principles.toml").write_text(
        f'[principles.A5]\nenabled = false\n[principles.A1]\nenabled = false\n[principles.A2]\nenabled = false\n[principles.A4]\nenabled = false\n[principles.A6]\nenabled = false\n[principles.T11]\n{selection}\n'
    )
    assert readiness(root, True) == 0
    return next(row for row in json.loads(capsys.readouterr().out)["checks"] if row["id"] == "T11")


@pytest.mark.parametrize(("name", "content", "tool"), [
    (".importlinter", "", "import-linter"),
    ("pyproject.toml", "[tool.importlinter]", "import-linter"),
    ("pom.xml", POM, "ArchUnit"),
    ("build.gradle", "testImplementation 'com.tngtech.archunit:archunit:1.0'", "ArchUnit"),
    ("build.gradle.kts", 'testImplementation("com.tngtech.archunit:archunit-junit5:1.0")', "ArchUnit"),
    (".dependency-cruiser.cjs", "module.exports = {}", "dependency-cruiser"),
    ("eslint.config.mjs", 'import boundaries from "eslint-plugin-boundaries"', "eslint-plugin-boundaries"),
    (".eslintrc.yml", "plugins:\n  - boundaries", "eslint-plugin-boundaries"),
    ("package.json", '{"eslintConfig":{"plugins":["boundaries"]}}', "eslint-plugin-boundaries"),
    (".eslintrc.json", '{"plugins":["boundaries"]}', "eslint-plugin-boundaries"),
])
def test_detected(tmp_path, capsys, name, content, tool):
    (tmp_path / name).write_text(content)
    row = doctor(tmp_path, capsys)
    assert row["status"] == "ok" and tool in row["detail"]


@pytest.mark.parametrize(("name", "content"), [
    (".importlinter.example", ""),
    ("pyproject.toml", '[project]\ndependencies = ["import-linter"]'),
    ("pom.xml", POM.replace("test", "compile")),
    ("build.gradle", "implementation 'com.tngtech.archunit:archunit:1.0'"),
    ("build.gradle.kts", '// testImplementation("com.tngtech.archunit:archunit:1.0")'),
    ("dependency-cruiser.md", ""),
    ("package.json", '{"devDependencies":{"eslint-plugin-boundaries":"1"}}'),
    ("eslint.config.mjs", '// import plugin from "eslint-plugin-boundaries"'),
    ("eslint.config.js", 'import plugin from "eslint-plugin-boundaries-extra"'),
    (".eslintrc.json", '{"plugins":["other"]}'),
])
def test_missing_only_warns(tmp_path, capsys, name, content):
    (tmp_path / name).write_text(content)
    row = doctor(tmp_path, capsys)
    assert row["status"] == "warn" and row["fix"]


@pytest.mark.parametrize("selection", ["", 'mode = "off"', 'enabled = false\nmode = "block"'])
def test_disabled(tmp_path, capsys, selection):
    (tmp_path / "pyproject.toml").write_text("invalid TOML")
    assert doctor(tmp_path, capsys, selection)["status"] == "skip"
