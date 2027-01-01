import json

import pytest
import test_gate_b1
from test_b1_count import commit, git, write
from test_gate_b1 import CHANGE, uf
from test_gate_b5 import plan

from ultra_flow import modules
from ultra_flow.modules import testing

repo = test_gate_b1.repo
PYTHON = "tests/test_values.py"
JAVA = "src/test/java/ValuesTest.java"
TS = "values.test.ts"
GOOD = 'def test_returns_value():\n    assert value, "expected a value"\n'
JUNIT = 'assertTrue(value, "expected a value");'
EXPECT = 'expect(value, "expected a value").toBe(true);'


def java(body):
    return f"class ValuesTest {{ @Test void returnsValue() {{\n{body}\n}} }}"


def typescript(body):
    return f'it("returns a value", () => {{\n{body}\n}});'


@pytest.fixture
def strict(repo):
    write(repo, ".ultra_flow/principles.toml", '[principles.T13]\nenabled = true\nmode = "block"\n')
    return repo


def scope(repo, path, source):
    plan(repo, path)
    write(repo, path, source)
    return uf(repo, "scope", CHANGE)


@pytest.mark.parametrize("path,source,reason", [
    (PYTHON, "def test_returns_value():\n    pass", "one assertion"),
    (PYTHON, GOOD + '    assert other, "other"\n', "one assertion"),
    (PYTHON, "def test_returns_value():\n    assert value", "message"),
    (PYTHON, GOOD.replace("returns_value", "value_present"), "verb"),
    (PYTHON, GOOD.replace("    assert", "    value = f()\n" * 11 + "    assert"), "under 12"),
    (PYTHON, "VALUE: int = 1\n" + GOOD.replace("assert value", "assert VALUE"), "shared constant"),
    (PYTHON, "def setUp(): pass\n" + GOOD, "setup"),
    (PYTHON, "def tearDown(): pass\n" + GOOD, "setup"),
    (PYTHON, "def setup_method(): pass\n" + GOOD, "setup"),
    (PYTHON, "@pytest.fixture(autouse=True)\ndef init(): pass\n" + GOOD, "setup"),
    ("tests/slow/test_values.py", "def test_returns_value(): assert value", "message"),
    (JAVA, java(JUNIT.replace("value,", "VALUE,")).replace("@Test", "static final int VALUE = 1; @Test"),
     "shared constant"),
    (TS, "const VALUE = true;\n" + typescript(EXPECT.replace("value,", "VALUE,")), "shared constant"),
    (JAVA, java(JUNIT * 2), "one assertion"),
    (JAVA, java("run();\n" * 11 + JUNIT), "under 12"),
    (JAVA, java(JUNIT).replace("@Test", "@BeforeEach void init() {} @Test"), "setup"),
    (JAVA, java(JUNIT).replace("returnsValue", "valuePresent"), "verb"),
    (TS, typescript(EXPECT * 2), "one assertion"),
    (TS, typescript("run();\n" * 11 + EXPECT), "under 12"),
    (TS, "describe('values', () => { beforeEach(init);" + typescript(EXPECT) + "});", "setup"),
    (TS, typescript(EXPECT).replace("returns a value", "a value"), "verb"),
])
def test_reject(strict, path, source, reason):
    result = scope(strict, path, source)
    assert result.returncode == 1 and f"T13: {path}:" in result.stdout and reason in result.stdout


@pytest.mark.parametrize("path,source", [
    (PYTHON, 'UNUSED = 1\n@pytest.fixture(autouse=False)\ndef value(): return 1\n' + GOOD),
    (PYTHON, "VALUE = False\ndef test_returns_value():\n    VALUE = True\n    assert VALUE, 'local'"),
    (PYTHON, GOOD.replace("    assert", "    value = f()\n" * 10 + "    assert")),
    (PYTHON, 'class TestCase:\n    def test_reads_value(self): self.assertEqual(value, 1, "value")'),
    (PYTHON, "async def test_rejects_input():\n    with pytest.raises(ValueError): await f()"),
    ("tests/slow/test_values.py", GOOD + '    assert other, "other"\n'),
    (JAVA, java('log("assertFalse(x)"); // assertFalse(x)\n' + "run();\n" * 9 + JUNIT)),
    (TS, typescript("/* expect(x) */ run();\n" * 10 + EXPECT)),
    ("values.spec.ts", "describe('values', () => { test('returns a value', () => " + EXPECT[:-1] + "); });"),
])
def test_accept(strict, path, source):
    result = scope(strict, path, source)
    assert result.returncode == 0, (result.stdout, result.stderr)


def test_reject_modified_body_only(strict):
    old = "def test_bad(): pass\n" + GOOD + "    run()\n"
    write(strict, PYTHON, old)
    commit(strict)
    assert scope(strict, PYTHON, old.replace("run()", "other()")).returncode == 0
    write(strict, PYTHON, old.replace("run()", 'assert other, "other"'))
    git(strict, "add", PYTHON)
    result = uf(strict, "scope", CHANGE)
    assert result.returncode == 1 and "one assertion (found 2)" in result.stdout
    assert "verb" not in result.stdout


def test_default_and_warn(repo):
    module = modules.discover()["t13"]
    assert module.default_mode == "off"
    assert testing.run(module) == []
    assert scope(repo, PYTHON, "def test_bad(): pass").returncode == 0
    report = modules.report_path(repo / ".ultra_flow", CHANGE)
    assert not report.exists()
    write(repo, ".ultra_flow/config.toml", '[modules.t13]\nmode = "warn"\n')
    assert uf(repo, "scope", CHANGE).returncode == 0
    assert json.loads(report.read_text())["module"] == "t13"
