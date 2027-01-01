import ast
import subprocess
import unittest
from pathlib import Path

PIN = "b8a9bd911937cfaa590fd9d5c768bcff72ccd4ae"


def methods(source):
    return {node.name: ast.dump(node) for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}


class Discovery(unittest.TestCase):
    def test_split_preserves_cases(self):
        original = methods(subprocess.check_output(["git", "show", f"{PIN}:tests/test_keys.py"]))
        moved = {"test_addkeys", "test_pickle"}
        expected = []
        for module, names in [("test_keys", original.keys() - moved), ("test_key_compat", moved)]:
            source = Path(f"tests/{module}.py").read_text()
            self.assertEqual(methods(source), {name: original[name] for name in names})
            expected.extend(f"tests.{module}.CacheKeysTest.{name}" for name in names)

        class Results(unittest.TestResult):
            def addSuccess(self, test):
                successes.append(test.id())

        successes = []
        result = Results()
        unittest.TestLoader().discover(".").run(result)
        self.assertTrue(result.wasSuccessful(), result.errors + result.failures)
        self.assertFalse(result.skipped)
        self.assertCountEqual([case for case in successes if case.startswith(
            ("tests.test_keys.", "tests.test_key_compat."))], expected)
