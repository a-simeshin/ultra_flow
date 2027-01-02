import json
import os
import re
import tomllib
from pathlib import Path

import pytest
from conftest import fake_tool

from ultra_flow import install, render
from ultra_flow.cli import main


@pytest.fixture(autouse=True)
def isolated_cli(tmp, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp / "home"))
    monkeypatch.setenv("PATH", str(tmp / "bin") + os.pathsep + os.environ["PATH"])
    fake_tool(tmp / "bin/gemini", """
from pathlib import Path
assert sys.argv[1:3] == ["extensions", "link"] and sys.argv[4:] == ["--consent"]
assert Path(sys.argv[3]) == Path(os.environ["GEMINI_CLI_HOME"]) / ".gemini/uf/ultra-flow"
assert (Path(sys.argv[3]) / "hooks/hooks.json").is_file()
Path(os.environ["HOME"], "linked").touch()
""")


@pytest.mark.parametrize("scope", ["local", "global"])
def test_extension_tree(tmp, monkeypatch, capsys, scope):
    monkeypatch.setenv("GEMINI_CLI_HOME", str(tmp / "private"))
    root = tmp / ("proj" if scope == "local" else "private") / ".gemini"
    args = ["-C", str(tmp / "proj"), "install", "gemini", f"--{scope}"]
    assert main([*args, "--dry-run"]) == 0
    assert not root.exists() and not (tmp / "home/linked").exists()
    golden = Path(__file__).parent / "golden/gemini.txt"
    expected = {"uf/ultra-flow/" + name: sha for sha, name in
                (line.split("  ") for line in golden.read_text().splitlines())}
    assert set(capsys.readouterr().out.splitlines()) == {str(root / name) for name in [*expected, install.MANIFEST]}
    assert main(args) == 0 and (tmp / "home/linked").exists()
    assert json.loads((root / install.MANIFEST).read_bytes()) == expected
    assert {p.relative_to(root).as_posix(): install.digest(p.read_bytes()) for p in root.rglob("*")
            if p.is_file() and p.name != install.MANIFEST} == expected
    extension = root / "uf/ultra-flow"
    assert json.loads((extension / "gemini-extension.json").read_bytes())["name"] == extension.name
    assert "uf next" in tomllib.loads((extension / "commands/uf-next.toml").read_text())["prompt"]
    assert not (tmp / "home/.gemini").exists()


def test_matchers_and_deadlines():
    hooks = json.loads(render.render_all()["gemini"]["hooks/hooks.json"])["hooks"]
    for event, groups in hooks.items():
        for group in groups:
            handler, = group["hooks"]
            assert handler["timeout"] == (30000 if event == "AfterTool" else 10000)
            assert handler["command"].startswith(f"uf hook gemini {event}")
    writes, shell = hooks["BeforeTool"]
    post, = hooks["AfterTool"]
    assert writes["hooks"][0]["command"].endswith(" || exit 2")
    for group, names in [(writes, ["write_file", "replace", "activate_skill"]), (shell, ["run_shell_command"]),
                         (post, ["write_file", "replace", "invoke_agent"])]:
        assert all(re.search(group["matcher"], name) for name in names)
        assert not any(re.search(group["matcher"], name) for name in ("read_file", "mcp_example_write_file", "replace_all"))


@pytest.mark.parametrize(("shell", "prefix"), [("powershell", "pwsh "), ("bash", "bash -c ")])
def test_configured_shell(tmp, shell, prefix):
    project = tmp / "proj"
    (project / ".ultra_flow/config.toml").write_text(f'shell = "{shell}"')
    assert main(["-C", str(project), "install", "gemini", "--local"]) == 0
    hooks = json.loads((project / ".gemini/uf/ultra-flow/hooks/hooks.json").read_bytes())["hooks"]
    command = hooks["BeforeTool"][0]["hooks"][0]["command"]
    assert command.startswith(prefix) and "exit 2" in command
