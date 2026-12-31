import pytest

from ultra_flow import cli, render, slot_cli


@pytest.fixture
def layers(tmp_path, monkeypatch):
    package = tmp_path / "package/slots"
    user = tmp_path / "config/ultra_flow/slots"
    project = tmp_path / ".ultra_flow/slots"
    for directory in (package, user, project):
        directory.mkdir(parents=True)
    monkeypatch.setattr(slot_cli, "PACKAGE", package)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "config"))
    monkeypatch.setattr(render, "FLOW", tmp_path / "flow")
    return package, user, project


def test_show_appends_layers_in_order(layers, tmp_path, capsys):
    for directory, text in zip(layers, ["Default", "Personal", "Local"], strict=True):
        (directory / "analyst.research.md").write_text(text, encoding="utf-8")
    assert cli.main(["-C", str(tmp_path), "slot", "show", "analyst.research"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "## package", "Default", "## user", "Personal", "## project", "Local",
    ]


def test_render_and_list_slots(layers, tmp_path, capsys, monkeypatch):
    root = render.FLOW
    (root / "commands").mkdir(parents=True)
    (root / "hooks.toml").write_text("hook = []", encoding="utf-8")
    (root / "commands/example.md").write_text(
        "{{SLOT:analyst.research}}\n{{SLOT:empty}}\n", encoding="utf-8"
    )
    rendered = render.render_all(root)
    command = rendered["claude-code"]["commands/example.md"]
    render.write(tmp_path / "adapters", rendered)
    monkeypatch.setattr(render, "adapters_dir", lambda: tmp_path / "adapters")
    assert command.splitlines()[0] == "Run `uf slot show analyst.research` and follow its output."

    package, user, project = layers
    (package / "analyst.research.md").touch()
    (project / "analyst.research.md").touch()
    (user / "unused.md").touch()
    assert cli.main(["-C", str(tmp_path), "slot", "list"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "analyst.research\tpackage, project", "empty\tnone", "unused\tuser (unknown)",
    ]


@pytest.mark.parametrize("name", ["../outside", r"..\outside", "bad name", "x;echo", ""])
def test_invalid_slot_name(name):
    with pytest.raises(SystemExit) as exc:
        cli.main(["slot", "show", name])
    assert exc.value.code == 2
