import json
from pathlib import Path

import pytest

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


@pytest.fixture
def monorepo(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / ".ultra_flow").mkdir(parents=True)
    (root / "services/api").mkdir(parents=True)
    (root / "services/api/pyproject.toml").write_text('[project]\ndependencies = ["Django>=5"]')
    (root / "web").mkdir()
    (root / "web/tsconfig.json").write_text("{}")
    (root / "web/package.json").write_text('{"dependencies":{"react":"19", "django":"1"}}')
    monkeypatch.chdir(root)
    assert main(["pack", "add", str(FIX / "valid")]) == 0
    for name, base, detect, commands in [
        ("uf-django", "uf-python", 'dependencies = ["django"]', 'test = "django-admin test"'),
        ("uf-react", "uf-typescript", 'dependencies = ["react"]', 'test = "vitest"'),
        ("uf-typescript", "", 'markers = ["tsconfig.json"]', 'lint = "eslint ."\ncheck.fast = "tsc"'),
    ]:
        directory = tmp_path / name
        directory.mkdir()
        kind = f'kind = "framework"\nbase = "{base}"' if base else 'kind = "language"'
        (directory / "pack.toml").write_text(f'name = "{name}"\nversion = "1"\n{kind}')
        (directory / "stack.toml").write_text(f'[detect]\n{detect}\n[commands]\n{commands}')
        assert main(["pack", "add", str(directory)]) == 0
    return root


def test_detect_monorepo(monorepo, capsys):
    (monorepo / "web/node_modules/example").mkdir(parents=True)
    (monorepo / "web/node_modules/example/tsconfig.json").touch()
    assert main(["stack", "detect", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "services/api": ["uf-python", "uf-django"], "web": ["uf-typescript", "uf-react"],
    }


def test_stack_for_changed_file(monorepo, capsys):
    assert main(["stack", "for", "web/src/a.ts"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result == {"path": "web", "stacks": ["uf-typescript", "uf-react"],
                      "commands": {"lint": "eslint .", "check": {"fast": "tsc"}, "test": "vitest"}}


def test_configured_paths(monorepo, capsys):
    (monorepo / ".ultra_flow/config.toml").write_text("""
[[paths]]
path = "."
stacks = ["uf-python"]
test = ["uv", "run", "pytest"]
[[paths]]
path = "web"
stacks = ["uf-typescript"]
check.fast = "npm test"
""")
    assert main(["stack", "for", "web/src/a.ts"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "path": "web", "stacks": ["uf-typescript"], "commands": {"lint": "eslint .", "check": {"fast": "npm test"}},
    }
    assert main(["stack", "for", "website/main.py"]) == 0
    assert json.loads(capsys.readouterr().out)["commands"]["test"] == ["uv", "run", "pytest"]


def test_unknown_without_packs(tmp_path, capsys):
    (tmp_path / "service").mkdir()
    (tmp_path / "service/go.mod").touch()
    assert main(["-C", str(tmp_path), "stack", "detect", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"service": ["unknown"]}


def test_dependency_names_require_a_local_base(monorepo, capsys):
    (monorepo / "web/tsconfig.json").unlink()
    (monorepo / "services/api/pyproject.toml").write_text('[project]\nname = "django"\ndependencies = ["django-extra"]')
    assert main(["stack", "detect"]) == 0
    assert capsys.readouterr().out.splitlines() == ["services/api: uf-python", "web: unknown"]


def test_unknown_configured_path_keeps_project_commands(monorepo, capsys):
    (monorepo / ".ultra_flow/config.toml").write_text("""
[[paths]]
path = "custom"
stacks = ["not-installed"]
check.fast = ["make", "check"]
""")
    assert main(["stack", "for", "custom/deleted"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "path": "custom", "stacks": ["unknown"], "commands": {"check": {"fast": ["make", "check"]}},
    }


@pytest.fixture
def local_stack(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    directory = tmp_path / ".ultra_flow"
    directory.mkdir()
    assert main(["new", "stack", "--project", "custom"]) == 0
    capsys.readouterr()
    return directory / "stacks/custom"


def test_scaffold_stack(local_stack):
    assert stacks.check(local_stack) == []
    assert (local_stack / "knowledge").is_dir()
    for kind in ("failing", "passing"):
        assert any((local_stack / "fixtures" / kind).iterdir())
    (local_stack / "stack.toml").write_text("# edited")
    assert main(["new", "stack", "--project", "custom"]) == 1
    assert (local_stack / "stack.toml").read_text() == "# edited"


def doctor_stack(capsys):
    main(["doctor", "--json"])
    return next(row for row in json.loads(capsys.readouterr().out)["checks"] if row["id"] == "stack:custom")


def test_doctor_gates_block_on_both_fixtures(local_stack, capsys):
    from ultra_flow import config

    directory = local_stack.parents[1]
    assert main(["config", "set", "stacks.custom.mode", "block"]) == 0
    capsys.readouterr()

    def mode():
        return config.load(directory)["stacks.custom.mode"][0]

    assert mode() == "warn"
    assert doctor_stack(capsys)["status"] == "ok"
    assert mode() == "block"
    (local_stack / "fixtures/passing/check.py").write_text("raise SystemExit(3)")
    assert mode() == "warn"
    row = doctor_stack(capsys)
    assert row["status"] == "fail" and "passing test: expected pass, got exit 3" in row["detail"]
    assert mode() == "warn"
    (local_stack / "stack.toml").write_text('[commands]\ncheck.fast = "python -c pass"')
    row = doctor_stack(capsys)
    assert row["status"] == "fail" and "failing check.fast: expected fail" in row["detail"]


def test_project_inherits_pack_commands(local_stack, tmp_path, capsys):
    base = tmp_path / "base"
    base.mkdir()
    (base / "pack.toml").write_text('name = "uf-base"\nversion = "1"\nkind = "language"')
    (base / "stack.toml").write_text('[detect]\nmarkers = ["custom.file"]\n[commands]\ntest = "false"\nlint = ["python", "check.py"]')
    assert main(["pack", "add", str(base)]) == 0
    (local_stack / "stack.toml").write_text('extends = "uf-base"\n[commands]\ntest = "python check.py"')
    (tmp_path / "custom.file").touch()
    assert main(["stack", "for", "src/example"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["stacks"] == ["uf-base", "custom"]
    assert result["commands"] == {"test": "python check.py", "lint": ["python", "check.py"]}
    assert doctor_stack(capsys)["status"] == "ok"

    out = tmp_path / "export"
    assert main(["pack", "export", "custom", str(out)]) == 0
    local_stack.rename(tmp_path / "original")
    assert main(["pack", "add", str(out)]) == 0
    assert main(["stack", "for", "src/example"]) == 0
    assert json.loads(capsys.readouterr().out) == result


@pytest.mark.parametrize("base", ["", "uf-java"])
def test_export_golden(local_stack, tmp_path, base):
    out = tmp_path / "export"
    if base:
        (local_stack / "stack.toml").write_bytes(b'extends = "uf-java"\r\n# keep this comment\r\n')
    (local_stack / "knowledge/example").write_bytes(b"\x00\xff\r\n")
    assert main(["pack", "export", "custom", str(out)]) == 0
    kind = 'kind = "framework"\nbase = "uf-java"\n' if base else 'kind = "language"\n'
    expected = {p.relative_to(local_stack): p.read_bytes() for p in local_stack.rglob("*") if p.is_file()}
    expected[Path("pack.toml")] = ('name = "custom"\nversion = "0.1.0"\n' + kind).encode()
    assert {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()} == expected
    assert stacks.check(out) == []
    assert main(["pack", "export", "custom", str(out)]) == 1
    assert main(["pack", "export", "custom", str(local_stack / "nested")]) == 1
