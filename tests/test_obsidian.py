import json
import os

import pytest

from ultra_flow import cli, config, context
from ultra_flow.modules.builtins import BUILTINS


@pytest.fixture
def vault(tmp, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "config"))
    monkeypatch.setattr(context, "BUNDLE", tmp / "bundle")
    root = tmp / "proj/vault"
    (root / "QA").mkdir(parents=True)
    (root / "QA/index.md").write_text(
        "# Testing\n#testing [[#Heading]] [[Note#Section|alias]] `#snippet` #123\n"
        "````python\n#tag\n```\n#still_code\n````\n~~~\n#example\n~~~\n"
    )
    (root / "tags.md").write_text("---\ntags:\n  - QA\ntopic: tests/unit\n---\n#unit/test-case\n")
    monkeypatch.chdir(root.parent)
    return root


def test_project_vault_selection(vault, capsys):
    state = vault.parent / ".ultra_flow"
    (state / "config.toml").write_text('[modules.knowledge-obsidian.params]\nvaults = ["vault"]\n')
    assert cli.main(["context", "--tags", "testing"]) == 0
    output = capsys.readouterr().out
    assert "[obsidian]" in output and (vault / "QA/index.md").read_text() in output
    assert cli.main(["context", "--tags", "tag"]) == 0
    assert not capsys.readouterr().out
    assert context.select(state, set(), vocab=True) == (["qa", "testing", "unit/test-case"], [])


def test_user_vault_priority_and_tags(vault, capsys):
    config.user_file().parent.mkdir(parents=True)
    config.user_file().write_text(f"[modules.knowledge-obsidian.params]\nvaults = [{json.dumps(str(vault))}]\n")
    context.BUNDLE.mkdir()
    (context.BUNDLE / "rule.md").write_text("---\ntags: [qa]\ntopic: tests/unit\n---\nBundle")
    assert cli.main(["context", "--tags", "unit/test-case"]) == 0
    assert not capsys.readouterr().out
    assert cli.main(["context", "--tags", "qa,UNIT/test-case"]) == 0
    output = capsys.readouterr().out
    assert "[obsidian]" in output and "[bundle]" not in output


def test_note_and_vault_versions(vault):
    provider = BUILTINS["knowledge-obsidian"]
    path = vault / "tags.md"
    params = {"vaults": [str(vault)]}
    note, = provider({"params": params, "tags": ["testing"]})["items"]
    assert note["topic"] == "QA/index.md"
    initial = provider({"operation": "version", "params": params})
    os.utime(path, (1000, 1000))
    note = provider({"operation": "fetch", "params": params, "path": str(path)})["item"]
    assert note["version"] == str(path.stat().st_mtime_ns)
    assert provider({"operation": "version", "params": params}) != initial
