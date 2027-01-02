import json
import sys
from pathlib import Path

import pytest
from conftest import fake_tool

from ultra_flow import config, providers, sources, stacks
from ultra_flow.commands import main
from ultra_flow.project import Project
from ultra_flow.run import CommandResult


@pytest.fixture(autouse=True)
def project(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    for key in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(key, str(home))
    monkeypatch.delenv("ULTRA_FLOW", raising=False)
    root = tmp_path / "repo"
    state = root / ".ultra_flow"
    state.mkdir(parents=True)
    monkeypatch.chdir(root)
    return Project(root, state)


def pack(project, text):
    base = project.root.parent / "pack"
    base.mkdir()
    (base / "pack.toml").write_text('name = "uf-base"\nversion = "1"\nkind = "language"')
    (base / "stack.toml").write_text('[detect]\nmarkers = ["marker"]\n' + text)
    (project.root / "marker").touch()
    assert main(["pack", "add", str(base)]) == 0


def doctor(capsys, *args):
    capsys.readouterr()
    main(["doctor", "--json", *args])
    data = json.loads(capsys.readouterr().out)
    return {row["id"]: row for row in data["items" if args else "checks"]}


def test_missing_wheel_off_and_recover(project, monkeypatch, capsys):
    pack(project, '[grammar]\npackage = "uf-missing-grammar"\n[providers.other]\nwheel = "json"')
    monkeypatch.setattr(sources, "has_compiler", lambda: False)
    config.user_file().parent.mkdir(parents=True)
    config.user_file().write_text('[env]\nadmin = "no"\n[sources]\nkind = ["offline"]')
    rows = doctor(capsys)
    assert rows["provider:other"]["detail"].startswith("wheel")
    row = rows["provider:grammar"]
    assert row["detail"].startswith("off")
    assert "uv tool install ziglang --no-index" in row["fix"]
    assert "needs admin" not in row["fix"]
    assert main(["next"]) == 0
    out = capsys.readouterr().out
    assert "provider:grammar" in out and "off" in out and "python -m ziglang cc" in out
    monkeypatch.setattr(sources, "has_compiler", lambda: True)
    row = doctor(capsys, "--plan")["provider:grammar"]
    assert "sdist" in row["why"] and "--no-binary uf-missing-grammar" in row["command"]
    assert main(["next"]) == 0
    assert "ziglang" not in capsys.readouterr().out


def test_project_replaces_pack_and_runs_once_per_fixture(project, capsys):
    pack(project, '[providers.lint]\nwheel = "json"\nformat = "junit"')
    root = project.state / "stacks/custom"
    for kind in ("passing", "failing"):
        folder = root / "fixtures" / kind
        folder.mkdir(parents=True)
        (folder / "test.py").write_text(f'print("evidence {kind}")\nraise SystemExit({int(kind == "failing")})')
    (root / "stack.toml").write_text('extends = "uf-base"\n[providers.lint]\ncommand = ["python", "test.py"]\nformat = "private"')
    capsys.readouterr()
    assert main(["config", "list", "--json"]) == 0
    values = json.loads(capsys.readouterr().out)["values"]
    row, = [v for v in values if v["key"] == "providers.lint"]
    assert row["value"] == "project" and "project override" in row["source"]
    assert not (project.state / "runs/commands").exists()
    rows = doctor(capsys)
    assert rows["stack:custom"]["status"] == "ok"
    logs = (project.state / "runs/commands").glob("*-lint.log")
    assert sorted(p.read_text().strip() for p in logs) == ["evidence failing", "evidence passing"]


def test_wrapper_and_plugin(project, monkeypatch):
    monkeypatch.setattr(sources, "has_compiler", lambda: False)
    fake_tool(project.root / "mvnw", "print(sys.argv[1])")
    wrapper = "mvnw.cmd" if sys.platform == "win32" else "mvnw"
    spec = {"wrapper": wrapper, "command": ["lint:check"], "wheel": "uf-missing",
            "config": "pom.xml", "plugin": "lint-plugin", "fragment": "<plugin>lint-plugin</plugin>"}
    path = project.root / "pom.xml"
    path.write_text("<project/>")
    choice = providers.resolve(project.root, spec, {})
    assert choice.kind == "off" and "separate change" in choice.fix and spec["fragment"] in choice.fix
    assert path.read_text() == "<project/>"
    path.write_text(spec["fragment"])
    choice = providers.resolve(project.root, spec, {})
    assert choice.kind == "stack"
    result, parsed = providers.run(project, "lint", choice.command, spec)
    assert not result.exit_code and parsed is None and result.log_path.read_text().strip() == "lint:check"


def test_junit_failure_even_with_zero_exit(project):
    cmd = [sys.executable, "-c", """print('<testsuite><testcase name="x"><failure/></testcase></testsuite>')"""]
    result, parsed = providers.run(project, "test", cmd, {"format": "junit"})
    assert result.exit_code == 0 and parsed.failed == 1
    result, parsed = providers.run(project, "test", cmd, {"format": "json"})
    assert result.rejected and parsed is None and result.log_path.exists()


def test_schema_requires_wrapper_args_and_fragment():
    spec = {"wrapper": "mvnw", "command": "lint", "plugin": "lint-plugin"}
    errors = stacks.check_stack({"providers": {"lint": spec}}, Path("."))
    assert any("providers.lint.command" in error for error in errors)
    assert any("fragment" in error for error in errors)


def test_trusted_pack_build_failure_falls_back_to_wrapper(project, monkeypatch, capsys):
    root = project.root
    wrapper = "mvnw.cmd" if sys.platform == "win32" else "mvnw"
    (root / "pack.toml").write_text('name = "uf-demo"\nversion = "1"\nkind = "language"')
    (root / "stack.toml").write_text(f"""
[commands.check]
fast = ["python", "check.py"]
full = ["python", "check.py"]
[providers.lint]
wheel = "uf-missing"
wrapper = "{wrapper}"
command = ["lint"]
config = "pom.xml"
plugin = "lint-plugin"
fragment = "<plugin>lint-plugin</plugin>"
""")
    for kind in ("passing", "failing"):
        folder = root / "fixtures" / kind
        folder.mkdir(parents=True)
        (folder / "check.py").write_text(f'raise SystemExit({int(kind == "failing")})')
        fake_tool(folder / "mvnw", "assert sys.argv[1:] == ['lint']\nimport check")
        (folder / "pom.xml").write_text("lint-plugin")
    monkeypatch.setattr(sources, "has_compiler", lambda: True)
    builds = []

    def build(p, label, cmd, **kwargs):
        if label == "build-lint":
            builds.append(cmd)
            return CommandResult(1, 0, root / "build.log")
        return original(p, label, cmd, **kwargs)


    original = providers.run_project_command
    monkeypatch.setattr(providers, "run_project_command", build)
    assert main(["doctor", "--stack", str(root)]) == 0
    assert len(builds) == 1 and "--no-binary" in builds[0] and "--target" in builds[0]
    (root / "fixtures/passing/pom.xml").write_text("")
    assert main(["doctor", "--stack", str(root)]) == 1
    assert "separate change" in capsys.readouterr().err
