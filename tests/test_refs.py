"""Check the stack reference inventory even in shallow checkouts without origin/v1."""

import re
from pathlib import Path

import pytest

from ultra_flow.context import BUNDLE, dictionary, page

ROOT = Path(__file__).resolve().parents[1]
# Pages left after the knowledge value review (docs/knowledge-review.md); v1 had 5, 10, 9, 13 and 3.
COUNTS = {"java-patterns": 3, "java-testing": 3, "python-patterns": 4, "python-testing": 3, "react-patterns": 1}


@pytest.mark.parametrize("source,count", COUNTS.items())
def test_stack_references(source, count):
    stack = source.split("-")[0]
    pack = ROOT / "packs" / f"uf-{stack}"
    paths = list((pack / "knowledge").glob(f"{source}-*.md"))
    assert len(paths) == count
    known = set(dictionary(page((BUNDLE / "tags.md").read_text(encoding="utf-8"))[1]))
    local = set(dictionary(page((pack / "tags.md").read_text(encoding="utf-8"))[1]))
    for path in paths:
        text = path.read_text(encoding="utf-8")
        fields, body = page(text)
        assert fields["topic"] == path.stem
        assert fields["version"] and body.strip()
        assert stack in fields["tags"]
        assert set(fields["tags"]) <= known & local
        assert not re.search(r"<!-- /?section:|[\u2014\u0400-\u04ff]", text), path
