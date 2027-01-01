import json
import tomllib

import pytest

from ultra_flow import commands, config, profile_cli


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / ".config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / ".cache"))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    root = tmp_path / "project"
    state = root / ".ultra_flow"
    directory = state / "coexist"
    directory.mkdir(parents=True)
    (state / "config.toml").write_text('[[paths]]\nglob = "**"\nprofile = "software"\n')
    for name in ("alpha", "beta", "absent"):
        (directory / f"{name}.toml").write_text(f"""
schema_version = 1
id = "{name}"
name = "{name.title()}"
version_range = ">=1"
[detect]
files = ["{name}"]
[integration]
takes_over = ["Plan {name}"]
stays = ["Review {name}"]
shared_artifacts = ["{name}.md"]
user_commands = ["/{name}"]
configure_uf = ["Connect {name}"]
configure_theirs = ["Disable {name} commits"]
[[interview]]
id = "plans"
question = "Keep {name} plans?"
[[readiness]]
id = "setup"
why = "Connect {name} to uf"
command = "{name} setup --local"
check = 'python -c "import pathlib, sys; sys.exit(not pathlib.Path(sys.argv[1]).exists())" "{name} ready"'
needs_admin = {str(name == "alpha").lower()}
optional = {str(name == "beta").lower()}
""")
        if name != "absent":
            (root / name).touch()
    return root


@pytest.fixture
def uf(project, capsys):
    def call(*args, code=0):
        result = commands.main(["-C", str(project), *args])
        output = capsys.readouterr()
        assert result == code, (output.out, output.err)
        return output.out
    return call


def test_interview_confirm_resume_and_store(uf):
    for key in profile_cli.QUESTIONS:
        if key == "tools.frameworks":
            break
        uf("profile", "set", key, "public" if key == "sources.kind" else "example")
    question = json.loads(uf("profile", "next-question"))
    assert question["action"] == "confirm" and question["detected"] == ["alpha", "beta"]
    uf("profile", "set", "tools.frameworks", json.dumps(question["detected"]))
    for name in ("alpha", "beta"):
        field = f"solutions.{name}.plans"
        assert json.loads(uf("profile", "next-question")) == {
            "action": "ask", "key": field, "question": f"Keep {name} plans?"}
        uf("profile", "set", field, name)
    assert json.loads(uf("profile", "next-question"))["key"] == "tools.tracker"
    uf("profile", "set", "solutions.absent.plans", "no", code=1)
    profile = tomllib.loads(config.user_file().with_name("profile.toml").read_text())
    assert profile["solutions"] == {"alpha": {"plans": "alpha"}, "beta": {"plans": "beta"}}


def test_plan_sections_and_recheck(project, uf, tmp_path):
    def plan():
        data = json.loads(uf("doctor", "--plan", "--json", code=1))
        return {i["solution"]: i for i in data["items"] if "solution" in i}

    text = uf("doctor", "--plan", code=1)
    for name in ("alpha", "beta"):
        assert f"Plan {name}" in text and f"{name} setup --local" in text
        assert f"Disable {name} commits" in text and f"/{name}" in text
    assert "absent setup" not in text
    items = plan()
    assert items["alpha"]["part"] == "install" and items["alpha"]["needs_admin"]
    assert items["beta"]["part"] == "optional"
    marker = project / "alpha ready"
    marker.touch()
    assert plan()["alpha"]["part"] == "ready"
    snapshot, = (tmp_path / ".cache/ultra_flow/plan").glob("*.json")
    assert items["alpha"]["id"] in json.loads(snapshot.read_text())["done"]
    assert "alpha setup" not in uf("next")
    marker.unlink()
    assert plan()["alpha"]["part"] == "install"
    assert "alpha setup" in uf("next")


def test_tracker_and_wiki_use_modules(uf):
    uf("profile", "set", "tools.tracker", "Alpha")
    uf("profile", "set", "tools.knowledge", '["Beta", "Obsidian"]')
    data = json.loads(uf("doctor", "--plan", "--json", code=1))
    assert data["solutions"] == []
    assert data["routes"] == {"Alpha": "tracker", "Beta": "knowledge-mcp", "Obsidian": "knowledge-obsidian"}
