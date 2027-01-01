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


def test_context7_keeps_restrictions(repo, tmp, echo, capsys, monkeypatch, ctx7):
    user = tmp / "wiki"
    monkeypatch.setattr(config, "user_okf_path", lambda: user)
    fields = "tags: [lib]\ntopic: lib"
    for root in (repo, user):
        write(root, "pin.md", fields + "\nrestricts: lib")
    write(context.BUNDLE, "old.md", fields)
    result = query(capsys, "--tags", "lib")
    assert [i["source"] for i in result["items"]] == ["project", "user", "context7"]
    assert result["overrides"] == ["context7 overrides provider-echo on lib", "context7 overrides bundle on lib"]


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


def test_registered_adr_only(repo, capsys):
    adr = Path("docs/adr/storage/001.md")
    adr.parent.mkdir(parents=True)
    adr.write_text("# Use SQLite\n")
    Path("GLOSSARY.md").write_text("Private terms")
    assert query(capsys, "--tags", "adr,glossary")["items"] == []
    (repo.parent / "config.toml").write_text('knowledge.project_docs = ["docs/adr/**"]\n')
    (item,) = query(capsys, "--tags", "adr")["items"]
    assert item["source"] == "project" and item["body"] == "# Use SQLite\n"
    assert item["topic"] == adr.as_posix() and item["tags"] == ["adr"]
    assert query(capsys, "--tags", "glossary")["items"] == []
    assert "adr" in query(capsys, "--vocab")
    req = {"state": str(repo.parent.resolve()), "operation": "fetch", "path": item["path"]}
    assert context.provide("project", req)["item"]["topic"] == adr.as_posix()


@pytest.mark.parametrize("kind", ["glossary", "product", "design"])
def test_registered_doc_keeps_tags(repo, capsys, kind):
    name = f"{kind.upper()}.md"
    write(Path.cwd(), name, "tags: [extra]\ntopic: ignored")
    (repo.parent / "config.toml").write_text(f'[knowledge]\nproject_docs = ["{name}"]\n')
    assert query(capsys, "--tags", kind)["items"] == []
    (item,) = query(capsys, "--tags", f"{kind},extra")["items"]
    assert item["tags"] == sorted([kind, "extra"]) and item["topic"] == name


def test_project_doc_patterns_overlap_and_stay_in_repo(repo, tmp, capsys):
    adr = Path("docs/adr")
    adr.mkdir(parents=True)
    (adr / "001.md").write_text("Decision")
    (adr / "diagram.png").write_bytes(b"\x89PNG")
    outside = tmp / "outside.md"
    outside.write_text("Outside")
    (adr / "002.md").symlink_to(outside)
    (repo.parent / "config.toml").write_text('knowledge.project_docs = ["docs/adr/**", "docs/adr/*.md"]\n')
    assert [i["body"] for i in query(capsys, "--tags", "adr")["items"]] == ["Decision"]


@pytest.fixture
def ctx7(repo, monkeypatch):
    for key in ("CI", "UF_OFFLINE", "UV_OFFLINE"):
        monkeypatch.delenv(key, raising=False)
    Path("fake.py").write_text("""
import json, sys
from pathlib import Path
Path("sent.json").write_text(json.dumps([sys.argv[1:], sys.stdin.read()]))
print("Current API.")
""")
    path = repo.parent / "config.toml"
    path.write_text(f"""network.context7 = true
[modules.knowledge-context7.params]
command = {json.dumps([sys.executable, "fake.py"])}
package = "lib"
id = "/org/lib"
question = "How do I open a file?"
""")
    Path("uv.lock").write_text('[[package]]\nname = "lib"\nversion = "2.3.4"\n')
    return path


@pytest.mark.parametrize(("file", "lock"), [
    ("uv.lock", '[[package]]\nname = "lib"\nversion = "2.3.4"'),
    ("package-lock.json", '{"packages":{"node_modules/lib":{"version":"2.3.4"}}}'),
    ("package-lock.json", '{"dependencies":{"lib":{"version":"2.3.4"}}}'),
    ("pnpm-lock.yaml", "packages:\n  lib@2.3.4:\n    resolution: {}"),
    ("yarn.lock", 'lib@^2.0.0, lib@~2.3.0:\n  version "2.3.4"'),
    ("yarn.lock", '"lib@npm:^2":\n  version: 2.3.4'),
])
def test_context7_api(ctx7, capsys, file, lock):
    Path("uv.lock").unlink()
    Path(file).write_text(lock)
    item, = query(capsys, "--tags", "lib")["items"]
    assert (item["kind"], item["source"], item["version"], item["body"]) == ("api", "context7", "2.3.4", "Current API.\n")


def test_context7_privacy(ctx7, repo, capsys):
    write(repo, "secret.md", "tags: [internal]", "private code and secrets")
    query(capsys, "--tags", "lib,internal,secret-token")
    assert json.loads(Path("sent.json").read_text()) == [
        ["docs", "/org/lib", "How do I open a file?", "--tag", "2.3.4"], "",
    ]


@pytest.mark.parametrize("switch", ["UF_OFFLINE", "UV_OFFLINE", "CI", "disabled", "unset"])
def test_context7_off(ctx7, switch, monkeypatch, capsys):
    if switch in ("disabled", "unset"):
        ctx7.write_text(ctx7.read_text().replace("network.context7 = true", "" if switch == "unset" else "network.context7 = false"))
    else:
        monkeypatch.setenv(switch, "1")
    assert cli.main(["context", "--tags", "lib"]) == 0
    assert not Path("sent.json").exists()
    assert "Context7 off" in capsys.readouterr().err


def test_context7_pack_parser(ctx7, tmp, capsys):
    Path("uv.lock").unlink()
    pack = tmp / "stack"
    pack.mkdir()
    (pack / "stack.toml").write_text('detect.markers = ["deps.lock"]\npaths.lockfile_patterns = ["deps.lock:{name}=={version}"]')
    Path("deps.lock").write_text("lib==1.2.3\n")
    assert cli.main(["pack", "add", str(pack)]) == 0
    capsys.readouterr()
    assert query(capsys, "--tags", "lib")["items"][0]["version"] == "1.2.3"


def test_context7_fail_open(ctx7, capsys):
    Path("fake.py").write_text("raise SystemExit(1)")
    assert cli.main(["context", "--tags", "lib,java"]) == 0
    output = capsys.readouterr()
    assert "Java basics." in output.out and "knowledge-context7 unavailable" in output.err


@pytest.mark.parametrize("lock", [
    "",
    '[[package]]\nname = "lib"\nversion = "file:private-project"',
    '[[package]]\nname = "lib"\nversion = "1"\n[[package]]\nname = "lib"\nversion = "2"',
])
def test_context7_no_unique_version(ctx7, capsys, lock):
    Path("uv.lock").write_text(lock)
    assert cli.main(["context", "--tags", "lib"]) == 0
    assert "missing or ambiguous locked version" in capsys.readouterr().err
    assert not Path("sent.json").exists()


def test_context7_default_command(ctx7, monkeypatch):
    from ultra_flow.modules.builtins import BUILTINS

    def run(command, **kwargs):
        assert command == ["ctx7", "docs", "/org/lib", "Public question?", "--tag", "2.3.4"]
        assert kwargs["stdin"] == subprocess.DEVNULL
        return subprocess.CompletedProcess(command, 0, "Docs")

    params = {"package": "lib", "id": "/org/lib", "question": "Public question?"}
    req = {"state": str(ctx7.parent), "params": params, "path": "/org/lib", "text": "Internal context"}
    provider = BUILTINS["knowledge-context7"]
    assert provider({**req, "operation": "version"}) == {"version": "2.3.4"}
    monkeypatch.setattr(subprocess, "run", run)
    assert provider({**req, "operation": "fetch"})["item"]["body"] == "Docs"
