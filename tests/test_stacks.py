from pathlib import Path

from ultra_flow import stacks
from ultra_flow.commands import main

FIX = Path(__file__).parent / "fixtures" / "stacks"


def test_valid_stack_passes(capsys):
    assert main(["stack", "check", str(FIX / "valid")]) == 0


def test_invalid_stack_names_each_field(capsys):
    assert main(["stack", "check", str(FIX / "invalid")]) == 1
    err = capsys.readouterr().err
    assert "pack.toml: base: required for a framework pack" in err
    assert "stack.toml: commands.lint: expected command" in err
    assert "stack.toml: extends: only project stacks" in err


def test_unknown_field_and_bad_token_rule():
    problems = stacks.check_stack({"comands": {}, "tokens": {"skip": {"rules": [{"id": "x", "pattern": "y", "in": "doc"}]}}}, FIX)
    assert "comands: unknown field" in problems
    assert any(p.startswith("tokens.skip.rules[0]") for p in problems)


def test_layers_merge():
    merged = stacks.load(FIX / "valid", FIX / "framework", FIX / "project")
    ids = [r["id"] for r in merged["tokens"]["skip"]["rules"]]
    assert ids == ["pytest-skip", "django-skip"]  # framework tokens extend the language list
    assert merged["commands"]["lint"] == "ruff check src"  # the project overrides one command
    assert merged["commands"]["test"] == "pytest -q -p django"
    assert merged["commands"]["bootstrap"] == "uv sync"
    assert merged["commands"]["check"] == {"fast": "pytest -q -x", "full": "pytest -q"}
    assert "extends" not in merged


def test_override_replaces_token_group():
    merged = stacks.merge({"tokens": {"skip": {"rules": [{"id": "a"}]}}},
                          {"tokens": {"skip": {"override": True, "rules": [{"id": "b"}]}}})
    assert merged["tokens"]["skip"]["rules"] == [{"id": "b"}]


def test_schema_markdown(capsys):
    assert main(["stack", "schema", "--markdown"]) == 0
    out = capsys.readouterr().out
    assert "| `commands.check.fast` |" in out and "| `requires_uf` |" in out


def test_reference_doc_is_current():
    assert (Path(__file__).parents[1] / "docs" / "stacks.md").read_text(encoding="utf-8") == stacks.schema_markdown()
