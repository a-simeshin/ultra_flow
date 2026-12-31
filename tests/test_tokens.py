import tomllib
from pathlib import Path

import pytest

from ultra_flow import packs
from ultra_flow.scan.tokens import Hit, find, load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
GROUPS = {"mock_framework", "call_assertion", "sleep", "private_access", "clock_random", "output_log", "port_literal"}


def install(state, lang):
    pack = packs.install(str(PACKS / f"uf-{lang}"))
    packs.write_lock(state, {pack.name: pack})
    return load_rules(state)


@pytest.mark.parametrize("lang", ["python", "java", "typescript"])
def test_stack_lists(lang):
    with (PACKS / f"uf-{lang}" / "stack.toml").open("rb") as stream:
        groups = tomllib.load(stream)["tokens"]
    assert groups.keys() == GROUPS
    for section in groups.values():
        assert section["rules"]
        for rule in section["rules"]:
            assert rule["id"] and rule["pattern"] and rule["in"] in ("code", "string")


@pytest.mark.parametrize("lang,path,comment,call,assertion", [
    ("python", "test_x.py", "#", "time.sleep", "m.assert_called_once_with()"),
    ("java", "X.java", "//", "Thread.sleep", "Mockito.verify (m)"),
    ("typescript", "x.test.ts", "//", "waitForTimeout", "expect(m).toHaveBeenCalled()"),
])
def test_added_tokens(tmp_path, lang, path, comment, call, assertion):
    rules = install(tmp_path, lang)
    source = f'''{call}(1);
{comment} {call}(2) localhost:1234
url = "π {call}(3) http://localhost:8080";
other{call}(4); {call}Extra(5);
{call}(6); {comment} {call}(7)
{assertion};
'''
    hits = find(path, source, range(2, 7), rules)
    assert [(h.line, h.text) for h in hits if h.group != "mock_framework"] == [
        (3, "localhost:8080"), (5, call),
        (6, {"python": "assert_called_once_with", "java": "verify(", "typescript": "toHaveBeenCalled"}[lang]),
    ]


def test_python_multiline_string_and_expression(tmp_path):
    rules = install(tmp_path, "python")
    text = '''message = """
time.sleep(1) localhost:8080
"""
s = f"time.sleep(2) {time . sleep(3)}"
'''
    assert find("x.py", text, [2, 4], rules) == [
        Hit("localhost", "port_literal", 2, "localhost:8080"),
        Hit("time.sleep", "sleep", 4, "time.sleep"),
    ]


def test_template_and_block_comment(tmp_path):
    rules = install(tmp_path, "typescript")
    text = """/*
console.log('localhost:123')
*/
const s = `console.log localhost:8080 ${Date.now()}`;
"""
    assert find("x.ts", text, [2, 4], rules) == [
        Hit("localhost", "port_literal", 4, "localhost:8080"),
        Hit("Date.now", "clock_random", 4, "Date.now"),
    ]


def test_project_extends_and_replaces_groups(tmp_path):
    state = tmp_path / ".ultra_flow"
    stack = state / "stacks/team"
    stack.mkdir(parents=True)
    install(state, "python")
    (stack / "stack.toml").write_text("""
[tokens.sleep]
rules = [{id = "delay", pattern = "delay", in = "code"}]
[tokens.output_log]
override = true
rules = [{id = "log", pattern = "logger.info", in = "code"}]
""", encoding="utf-8")
    text = 'print("x"); delay(); time.sleep(1); logger.info("x")'
    assert [h.id for h in find("x.py", text, [1], load_rules(state))] == ["delay", "time.sleep", "log"]
