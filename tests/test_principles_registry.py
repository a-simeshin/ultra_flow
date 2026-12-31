from pathlib import Path

from ultra_flow.cli import main
from ultra_flow.principles.registry import PRINCIPLES


def test_doc_table_matches_cli(capsys):
    doc = (Path(__file__).resolve().parents[1] / "docs/principles.md").read_bytes()
    assert b"\xe2\x80\x94" not in doc
    table = b"".join(line for line in doc.splitlines(keepends=True) if line.startswith(b"|"))
    assert main(["principles", "list", "--format", "md"]) == 0
    assert capsys.readouterr().out.encode() == table
    assert main(["principles", "list"]) == 0
    assert capsys.readouterr().out.encode() == table


def test_registry():
    groups = {
        "core": {"human approval", "A1", "B2", "B3", "B4"},
        "recommended": {"A2", "A4", "A5", "A6", "B1", "B6", "B7", "B9", "B10", "T10", *(f"T{i}" for i in range(1, 9))},
        "strict": {"A3", "B5", "B8", "B11", "T11", "T12", "T13"},
        "mechanism": {"T9", "T14"},
    }
    expected = {key: group for group, keys in groups.items() for key in keys}
    assert sorted(p.id for p in PRINCIPLES) == sorted(expected)
    for p in PRINCIPLES:
        assert p.group == expected[p.id]
        assert p.level == ("B" if p.id == "human approval" else p.id[0])
        assert p.default_mode == ("warn" if p.id == "B11" else "off" if p.group == "strict" else "block")
        assert p.scope == ("core" if p.id == "human approval" else "software" if p.level == "T" or p.id == "B11" else "any")
        assert p.principle and p.epic and len(p.check.splitlines()) == 1
