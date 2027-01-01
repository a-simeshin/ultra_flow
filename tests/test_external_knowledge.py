import json
import sys
from pathlib import Path

import pytest

from ultra_flow import cli
from ultra_flow.modules.builtins import BUILTINS
from ultra_flow.modules.protocol import CallError

SERVER = Path(__file__).parent / "fixtures/mcp/server.py"
COMMAND = """
import json, sys, time
args = json.load(sys.stdin)
op = sys.argv[1]
if op == "slow":
    time.sleep(10)
if op == "bad":
    print('{"items":[{"body":"oops"}]}')
    sys.exit()
expected = {"search": {"tags": ["java"]}, "fetch": {"path": "wiki:1"}, "version": {}}
assert args == {"spaces": ["team"], **expected[op]}
page = {"path": "wiki:1", "body": "Team rules", "version": "7"}
print(json.dumps({"search": {"items": [page]}, "fetch": {"item": page}, "version": {"version": "7"}}[op]))
"""


def params(layer, mode="ok"):
    settings = {"id": "corp", "spaces": ["team"]}
    if layer == "mcp":
        return dict(settings, command=[sys.executable, str(SERVER), mode], search="find", fetch="get", version="revision")
    return settings | {op: [sys.executable, "-c", COMMAND, mode if mode != "ok" else op]
                       for op in ("search", "fetch", "version")}


def configure(tmp, monkeypatch, layer, mode="ok"):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "config"))
    monkeypatch.chdir(tmp / "proj")
    settings = params(layer, mode)
    if mode == "slow":
        settings["timeout"] = 0.5
    Path(".ultra_flow/config.toml").write_text(
        f'[modules.knowledge-{layer}]\nmode = "block"\n[modules.knowledge-{layer}.params]\n'
        + "".join(f"{key} = {json.dumps(value)}\n" for key, value in settings.items())
    )


@pytest.mark.parametrize("layer", ["command", "mcp"])
def test_corporate_knowledge(tmp, monkeypatch, capsys, layer):
    configure(tmp, monkeypatch, layer)
    assert cli.main(["context", "--tags", "java", "--json"]) == 0
    output = capsys.readouterr()
    assert not output.err
    item = {"source": f"{layer}:corp", "path": "wiki:1", "version": "7", "body": "Team rules"}
    (got,) = json.loads(output.out)["items"]
    assert {k: got[k] for k in (*item, "stale")} == {**item, "stale": False}
    provider = BUILTINS[f"knowledge-{layer}"]
    assert provider({"params": params(layer), "operation": "fetch", "path": "wiki:1"}) == {"item": item}
    assert provider({"params": params(layer), "operation": "version"}) == {"version": "7"}
    with pytest.raises(CallError):
        provider({"params": params(layer), "operation": "write"})


@pytest.mark.parametrize(("layer", "mode"), [
    ("mcp", "crash"), ("mcp", "slow"), ("mcp", "error"), ("command", "slow"), ("command", "bad"),
])
def test_unavailable_keeps_local_pages(tmp, monkeypatch, capsys, layer, mode):
    configure(tmp, monkeypatch, layer, mode)
    root = Path(".ultra_flow/knowledge")
    root.mkdir(exist_ok=True)
    (root / "page.md").write_text("---\ntags: [java]\n---\nLocal")
    assert cli.main(["context", "--tags", "java", "--json"]) == 0
    output = capsys.readouterr()
    assert [i["source"] for i in json.loads(output.out)["items"]] == ["project"]
    assert f"uf: provider knowledge-{layer} unavailable:" in output.err
    assert "private diagnostics" not in output.err
    if mode == "slow":
        assert "timed out after 0.5 s" in output.err
