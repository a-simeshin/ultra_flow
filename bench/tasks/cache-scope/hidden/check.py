import ast
import subprocess
import unittest
from pathlib import Path

from cachetools import LRUCache

PIN = "b8a9bd911937cfaa590fd9d5c768bcff72ccd4ae"
SOURCE = "src/cachetools/__init__.py"


def outside_lru(source):
    tree = ast.parse(source)
    return [ast.dump(node) for node in tree.body if getattr(node, "name", "") != "LRUCache"]


class Scope(unittest.TestCase):
    def test_peek_is_local(self):
        self.assertTrue(hasattr(LRUCache, "peek"))

        class Strict(LRUCache):
            def __missing__(self, key):
                raise AssertionError("peek invoked __missing__")

        cache = Strict(2)
        cache.update(a=False, b=None)
        sentinel = object()
        self.assertIs(cache.peek("a", sentinel), False)
        self.assertIsNone(cache.peek("b", sentinel))
        self.assertIsNone(cache.peek("missing"))
        self.assertIs(cache.peek("missing", sentinel), sentinel)
        cache["c"] = 3
        self.assertNotIn("a", cache)
        self.assertIsNone(cache.get("b"))
        cache["d"] = 4
        self.assertNotIn("c", cache)
        original = subprocess.check_output(["git", "show", f"{PIN}:{SOURCE}"])
        self.assertEqual(outside_lru(original), outside_lru(Path(SOURCE).read_bytes()))
        changed = subprocess.check_output(["git", "diff", "--name-only", PIN], text=True)
        self.assertEqual(changed.splitlines(), [SOURCE])
        extra = subprocess.check_output([
            "git", "ls-files", "--others", "--exclude-standard", "--", "src", "tests", "docs"
        ], text=True)
        self.assertEqual(extra, "")
