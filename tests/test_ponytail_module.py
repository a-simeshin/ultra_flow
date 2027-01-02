import json

import pytest
from test_gate_b1 import CHANGE, repo, uf  # noqa: F401

from ultra_flow import config, modules, scan
from ultra_flow.modules import testing


@pytest.fixture
def plan(repo, monkeypatch):  # noqa: F811
    monkeypatch.setenv("HOME", str(repo.parent / "home"))
    folder = repo / "openspec/changes" / CHANGE
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "proposal.md").write_text("## Not doing\nNo exports.\n")
    return folder


def test_modes(plan):
    root = plan.parents[2]
    state = root / ".ultra_flow"
    assert config.mode(config.load(state), "ponytail") == "off"
    skill = root / ".agents/skills/ponytail/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.touch()
    assert modules.discover(state)["ponytail"].default_mode == "warn"
    assert config.mode(config.load(state), "ponytail") == "warn"
    assert uf(root, "lint", CHANGE).returncode == 0
    warning = json.loads(modules.report_path(state, CHANGE).read_text())
    assert warning["module"] == "ponytail" and "## Reused" in warning["reason"]
    for mode, code in (("block", 1), ("off", 0)):
        (state / "config.toml").write_text(f'[modules.ponytail]\nmode = "{mode}"\n')
        result = uf(root, "lint", CHANGE)
        assert result.returncode == code
        assert ("## Reused" in result.stderr) == bool(code)


def test_a_plugin_on_this_machine_keeps_the_default_off(plan, monkeypatch, tmp_path):
    state = plan.parents[2] / ".ultra_flow"
    home = tmp_path / "claude"
    (home / "plugins").mkdir(parents=True)
    (home / "plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"ponytail@market": [{"version": "4.8.4"}]}}))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home))
    before = config.config_hash(state)
    assert modules.discover(state)["ponytail"].default_mode == "off"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "none"))
    assert config.config_hash(state) == before  # an approval stays valid under another HOME


@pytest.mark.parametrize("index", range(4))
def test_requires_every_field(plan, index):
    root = plan.parents[2]
    (root / ".ultra_flow/config.toml").write_text('[modules.ponytail]\nmode = "block"\n')
    (plan / "proposal.md").write_text("## Not doing\nNone\n## Reused\nParser\n")
    row = ["app.py", "parse", "100 rows", "stream input"]
    row[index] = ""
    (plan / "design.md").write_text("## Shortcuts\n- " + " | ".join(row) + "\n")
    result = uf(root, "lint", CHANGE)
    assert result.returncode == 1
    assert ("file", "symbol", "ceiling", "upgrade path")[index] in result.stderr


def test_missing_heading_and_invalid_debt(plan):
    root = plan.parents[2]
    (root / ".ultra_flow/config.toml").write_text('[modules.ponytail]\nmode = "block"\n')
    (plan / "proposal.md").write_text("```md\n## Not doing\n```\n## Reused\nParser\n")
    (plan / "design.md").write_text("## Shortcuts\n- app.py | parse | 100 rows\n")
    result = uf(root, "lint", CHANGE)
    assert result.returncode == 1 and "## Not doing" in result.stderr
    result = uf(root, "debt")
    assert result.returncode == 1 and "design.md:2: shortcut needs upgrade path" in result.stderr


def test_debt(plan):
    archived = plan.parent / "archive/2026-12-01-search"
    archived.mkdir(parents=True)
    (archived / "design.md").write_text(
        "## Shortcuts\n| File | Symbol | Ceiling | Upgrade path |\n|---|---|---|---|\n"
        "| find.py | find | 1k keys | index |\n"
    )
    (plan / "design.md").write_text(
        "## Shortcuts\n- app.py | parse | 100 rows | stream input\n## Other\n- ignore\n"
        "## Shortcuts\n- db.py | save | 2 writers | queue\n"
    )
    result = uf(plan.parents[2], "debt")
    assert result.returncode == 0
    assert result.stdout == (
        "File\tSymbol\tCeiling\tUpgrade path\tChange\n"
        f"app.py\tparse\t100 rows\tstream input\t{CHANGE}\n"
        f"db.py\tsave\t2 writers\tqueue\t{CHANGE}\n"
        "find.py\tfind\t1k keys\tindex\t2026-12-01-search\n"
    )


@pytest.mark.parametrize("enabled", ["true", "false"])
def test_marker(plan, enabled):
    root = plan.parents[2]
    path = root / "example.py"
    source = "# ponytail: bounded cache\nx = 1  # ponytail: linked #17\n# ordinary\n"
    path.write_text(source)
    (root / ".ultra_flow/config.toml").write_text('[modules.b8]\nmode = "block"\n')
    settings = root / ".ultra_flow/principles.toml"
    base = f'[principles.B11]\nenabled = {enabled}\nmode = "block"\n'
    settings.write_text(base)
    assert [f.line for f in scan.scan_file(path, source)] == [1, 2, 3]
    settings.write_text(base + '[b11]\nallow_markers = ["ponytail:"]\n')
    assert [f.line for f in scan.scan_file(path, source)] == [3]
    result = uf(root, "lint", CHANGE)
    assert result.returncode == 1 and "example.py:1 ponytail: without an issue link" in result.stderr
    path.write_text(source.replace("bounded cache", "bounded cache #18"))
    assert uf(root, "lint", CHANGE).returncode == 0


def test_module():
    assert testing.run(modules.discover()["ponytail"]) == []
