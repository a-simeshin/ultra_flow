import json

import pytest
from test_hook import approve, event, reason, run

from ultra_flow import approval
from ultra_flow.principles import config as principles

DATA = {"schema_version": 1, "principles": {"B11": {"enabled": True, "mode": "block", "selected_by": "t", "selected_at": "2026-12-31"}},
        "b1": {"limit": 200, "exclude": ["tests/**"]}}
STATE = "proj/.ultra_flow"


@pytest.mark.parametrize("name, key", [("claude-code-S1-PreToolUse-Write.json", "file_path"),
                                       ("gigacode-S1-PreToolUse-write_file.json", "file_path")])
def test_write_to_principles_is_denied(tmp, name, key):
    principles.write(tmp / STATE, DATA)
    approve(tmp)
    payload = event(name, tmp)
    payload["tool_input"][key] = str(tmp / STATE / "principles.toml")
    dialect = name.split("-S1-")[0]
    out = run(dialect, payload["hook_event_name"], payload)
    text = json.dumps(out)
    assert "principles.toml is changed only through uf init --apply after approval" in text


def test_editing_principles_after_approval_unapproves(tmp):
    principles.write(tmp / STATE, DATA)
    approve(tmp)
    write = event("claude-code-S1-PreToolUse-Write.json", tmp)
    write["tool_input"]["file_path"] = str(tmp / "proj/src/allowed.txt")
    assert run("claude-code", "PreToolUse", write) is None  # approved and inside Files
    (tmp / STATE / "principles.toml").write_text((tmp / STATE / "principles.toml").read_text().replace("200", "900"))
    assert "not approved" in reason(run("claude-code", "PreToolUse", write))
    assert "principles.toml changed after approval" in approval.check(tmp / STATE, "demo-k3f9")


def test_line_endings_do_not_move_the_hash(tmp):
    principles.write(tmp / STATE, DATA)
    before = principles.digest(tmp / STATE)
    p = tmp / STATE / "principles.toml"
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
    assert principles.digest(tmp / STATE) == before


def test_schema_is_validated(tmp):
    assert principles.validate(DATA) == []
    bad = {"schema_version": 2, "principles": {"Z9": {}, "B1": {"enabled": "yes", "mode": "loud"}}, "b1": {"limit": 0}}
    problems = principles.validate(bad)
    assert len(problems) == 7 and any("Z9" in p for p in problems)
    with pytest.raises(ValueError):
        principles.write(tmp / STATE, bad)
