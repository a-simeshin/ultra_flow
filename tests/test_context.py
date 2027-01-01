import json
import subprocess
import sys
from pathlib import Path

import pytest
from test_project import uf_repo

from ultra_flow import cli, config, context, state


def write(root, name, fields, body="A rule."):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\ntype: Reference\n{fields}\n---\n{body}\n", encoding="utf-8")
    return path


@pytest.fixture
def repo(tmp, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "config"))
    monkeypatch.setattr(context, "BUNDLE", tmp / "bundle/knowledge")
    monkeypatch.chdir(tmp / "proj")
    root = Path(".ultra_flow/knowledge")
    write(root, "spring.md", "tags: [java, spring]")
    write(root, "java.md", "tags: [java]\nversion: '2'\ntimestamp: old", "Java basics.")
    write(root, "tests/unit.md", "tags:\n  - testing\n  - 'java' # stack\ntopic: tests/unit\nenforce: true\ntimestamp: 2026-12-31")
    return root


def query(capsys, *args):
    assert cli.main(["context", *args, "--json"]) == 0
    return json.loads(capsys.readouterr().out)


def test_select_whole_pages(repo, capsys):
    items = query(capsys, "--tags", "java,testing")["items"]
    assert items == query(capsys, "--tags", "testing, java,java")["items"]
    assert [(i["source"], Path(i["path"]).name, i["version"]) for i in items] == [
        ("project", "unit.md", "2026-12-31"), ("project", "java.md", "2")
    ]
    assert items[1]["body"] == "Java basics.\n"
    assert items[1]["topic"] == "java" and items[1]["enforce"] is False
    assert items[0]["topic"] == "tests/unit" and items[0]["enforce"] is True
    assert cli.main(["context", "--tags", "java"]) == 0
    output = capsys.readouterr().out
    assert "[project]" in output and "Java basics." in output and "(2)" in output


def test_task_and_explicit_tags(repo, capsys):
    path = repo.parent / "changes/demo-k3f9/contract.json"
    contract = state.read_json(path)
    contract["tasks"][0]["tags"] = ["java"]
    state.write_json(path, contract)
    assert query(capsys, "--task", "demo-k3f9/1") == query(capsys, "--tags", "java")
    assert query(capsys, "--task", "demo-k3f9/1", "--tags", "testing") == query(capsys, "--tags", "java,testing")
    assert cli.main(["context", "--task", "demo-k3f9/2"]) == 1
    assert "unknown task" in capsys.readouterr().err


def test_file_layers_and_vocabulary(repo, tmp, capsys):
    user = tmp / "wiki"
    config.user_file().parent.mkdir(parents=True)
    config.user_file().write_text(f"okf_path = {json.dumps(str(user))}\n")
    assert config.load(repo.parent)["okf_path"] == (str(user), "user")
    user.mkdir()
    (user / "tags.md").write_text("---\ntype: Dictionary\n---\n# Tags\n- unused: A known tag\n## Aliases\n- tests: testing\n")
    write(user, "index.md", "tags: [index]")
    write(user, "personal.md", "tags: [java]\ntopic: personal")
    write(context.BUNDLE, "core.md", "tags: [java]\ntopic: shared")
    pack = tmp / "stack"
    write(pack / "knowledge", "pack.md", "tags: [java]\ntopic: shared")
    assert cli.main(["pack", "add", str(pack)]) == 0
    capsys.readouterr()
    items = query(capsys, "--tags", "java")["items"]
    assert [(i["source"], Path(i["path"]).name) for i in items] == [
        ("project", "java.md"), ("user", "personal.md"), ("bundle", "core.md"), ("bundle", "pack.md")
    ]
    assert all(i["version"] for i in items)
    assert query(capsys, "--vocab") == ["java", "spring", "testing", "unused"]


def test_linked_worktree_uses_common_knowledge(repo, tmp, monkeypatch, capsys):
    main = uf_repo(tmp / "main")
    wt = tmp / "linked"
    subprocess.run(["git", "-C", str(main), "worktree", "add", "-q", str(wt)], check=True)
    write(main / ".ultra_flow/knowledge", "shared.md", "tags: [java]")
    write(wt / ".ultra_flow/knowledge", "local.md", "tags: [java]")
    monkeypatch.chdir(wt)
    assert [Path(i["path"]).name for i in query(capsys, "--tags", "java")["items"]] == ["shared.md"]


def test_hook_does_not_import_context():
    subprocess.run([sys.executable, "-c", """
import sys
from ultra_flow.cli import main
assert main(["hook", "claude-code", "PreToolUse"]) == 0
assert "ultra_flow.context" not in sys.modules
"""], input=json.dumps({"tool_name": "Read", "tool_input": {}, "cwd": str(Path.cwd())}), text=True, check=True)


ECHO = Path(__file__).parent / "fixtures/modules/provider-echo"


@pytest.fixture
def echo(repo, tmp, monkeypatch):
    import shutil

    shutil.copytree(ECHO, Path(".ultra_flow/modules/provider-echo"))
    toml = Path(".ultra_flow/modules/provider-echo/module.toml")
    toml.write_text(toml.read_text().replace('"python"', json.dumps(sys.executable)))
    monkeypatch.setenv("ECHO_MARK", str(tmp / "echo-runs"))
    return tmp / "echo-runs"


def test_custom_provider_items_carry_its_source_id_and_stale_flag(echo, capsys):
    write(context.BUNDLE, "echo.md", "tags: [echo]")
    result = query(capsys, "--tags", "java,echo")
    assert [(i["source"], i["path"], i["stale"]) for i in result["items"]] == [
        ("project", str(Path(".ultra_flow/knowledge/java.md").resolve()), False), ("provider-echo", "echo://echo", True)]
    assert result["overrides"] == ["project overrides provider-echo on java", "provider-echo overrides bundle on echo"]
    assert echo.read_text() == "search\n"


def test_slow_provider_fails_open(echo, monkeypatch, capsys):
    monkeypatch.setenv("ECHO_SLEEP", "5")
    Path(".ultra_flow/config.toml").write_text("[modules.provider-echo.params]\ntimeout = 0.5\n")
    assert cli.main(["context", "--tags", "java", "--json"]) == 0
    out = capsys.readouterr()
    assert [i["source"] for i in json.loads(out.out)["items"]] == ["project"]
    assert "uf: provider provider-echo unavailable: timed out after 0.5 s" in out.err


def test_provider_off_is_not_run(echo, capsys):
    Path(".ultra_flow/config.toml").write_text('[modules.provider-echo]\nmode = "off"\n[modules.knowledge-project]\nmode = "off"\n')
    assert query(capsys, "--tags", "java")["items"] == []
    assert not echo.exists()


def test_invalid_output_is_unavailable(echo, capsys):
    script = Path(".ultra_flow/modules/provider-echo/provider.py")
    script.write_text("print('not json')\n")
    assert cli.main(["context", "--tags", "java", "--json"]) == 0
    assert "uf: provider provider-echo unavailable: exit 0, invalid JSON" in capsys.readouterr().err


def test_builtin_provider_operations(repo):
    state_dir = str(Path(".ultra_flow").resolve())
    java = str(Path(".ultra_flow/knowledge/java.md"))
    found = context.provide("project", {"operation": "search", "tags": ["java"], "state": ".ultra_flow"})
    assert [Path(i["path"]).name for i in found["items"]] == ["java.md"] and "spring" in found["vocab"]
    assert context.provide("project", {"operation": "fetch", "path": java, "state": ".ultra_flow"})["item"]["version"] == "2"
    first = context.provide("project", {"operation": "version", "state": state_dir})["version"]
    write(repo, "new.md", "tags: [go]")
    assert context.provide("project", {"operation": "version", "state": state_dir})["version"] != first


def test_topic_overrides(repo, tmp, capsys, monkeypatch):
    user = tmp / "wiki"
    monkeypatch.setattr(config, "user_okf_path", lambda: user)
    fields = "tags: [testing]\ntopic: testing/mocks"
    write(repo, "project.md", fields)
    write(user, "personal.md", fields)
    write(context.BUNDLE, "default.md", fields)
    write(user, "fallback.md", "tags: [testing, python]")
    write(context.BUNDLE, "same.md", "tags: [python, testing]")
    result = query(capsys, "--tags", "testing,python")
    assert [i["topic"] for i in result["items"]] == ["testing/mocks", "python,testing"]
    assert sorted(result["overrides"]) == [
        "project overrides bundle on testing/mocks",
        "project overrides user on testing/mocks",
        "user overrides bundle on python,testing",
    ]


def test_context7_keeps_restrictions(repo, tmp, echo, capsys, monkeypatch):
    user = tmp / "wiki"
    monkeypatch.setattr(config, "user_okf_path", lambda: user)
    fields = "tags: [lib]\ntopic: lib"
    for root in (repo, user):
        write(root, "pin.md", fields + "\nrestricts: lib")
    write(context.BUNDLE, "old.md", fields)
    provider = repo.parent / "modules/knowledge-context7"
    provider.mkdir()
    manifest = (provider.parent / "provider-echo/module.toml").read_text()
    (provider / "module.toml").write_text(manifest.replace("provider-echo", provider.name))
    api = {"kind": "api", "topic": "lib", "path": "lib/docs", "version": "2", "body": "Current API."}
    (provider / "provider.py").write_text(f"print({json.dumps({'items': [api]})!r})")
    result = query(capsys, "--tags", "lib")
    assert [i["source"] for i in result["items"]] == ["project", "user", "knowledge-context7"]
    assert result["overrides"] == ["knowledge-context7 overrides provider-echo on lib", "knowledge-context7 overrides bundle on lib"]


def test_budget_counts_rendered_text_and_lists_overflow(repo, capsys):
    write(context.BUNDLE, "specific.md", "tags: [java, spring, testing]")
    tags = "java,spring,testing"
    result = query(capsys, "--tags", tags)
    assert [Path(i["path"]).name for i in result["items"]] == ["spring.md", "unit.md", "java.md", "specific.md"]
    first = result["items"][0]
    prompt = f"[project] {first['path']} ({first['version']})\n{first['body']}\n"
    budget = str((len(prompt) + 3) // 4)
    limited = query(capsys, "--tags", tags, "--budget", budget)
    assert limited["items"] == result["items"][:1]
    tiny = query(capsys, "--tags", tags, "--budget", "1")
    assert tiny["items"] == []
    assert [i["path"] for i in tiny["overflow"]] == [i["path"] for i in result["items"]]
    assert cli.main(["context", "--tags", tags, "--budget", "1"]) == 0
    output = capsys.readouterr()
    assert not output.out and output.err.count("uf: overflow:") == 4


def test_budget_does_not_restore_overridden_pages(repo, capsys):
    write(repo, "big.md", "tags: [big]", "x" * 1000)
    write(context.BUNDLE, "small.md", "tags: [big]")
    result = query(capsys, "--tags", "big,java", "--budget", "100")
    assert [i["topic"] for i in result["items"]] == ["java"]
    assert [i["topic"] for i in result["overflow"]] == ["big"]
    assert result["overrides"] == ["project overrides bundle on big"]
    assert cli.main(["context", "--tags", "java", "--budget", "-1"]) == 2


def test_invalid_provider_tags_fail_open(echo, capsys):
    script = Path(".ultra_flow/modules/provider-echo/provider.py")
    script.write_text("""print('{"items":[{"body":"rule","version":"1","path":"echo","tags":null}]}')""")
    assert cli.main(["context", "--tags", "java", "--budget", "100"]) == 0
    output = capsys.readouterr()
    assert "Java basics." in output.out and "provider-echo unavailable" in output.err
