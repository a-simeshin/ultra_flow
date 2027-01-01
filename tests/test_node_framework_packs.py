import json
import shutil
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
TOKENS = {
    "uf-express": "app.router.stack",
    "uf-nestjs": "overrideGuard(",
}


@pytest.fixture(params=TOKENS)
def pack(request):
    return PACKS / request.param


def test_detect_framework(pack, tmp_path, capsys):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for name in ("uf-typescript", *TOKENS):
        assert main(["-C", str(root), "pack", "add", str(PACKS / name)]) == 0
    capsys.readouterr()
    stack = stacks.load(PACKS / "uf-typescript", pack)
    assert set(stack["validators"]) <= modules.discover(state).keys()
    assert stack["commands"]["typecheck"] == ["npx", "--no", "--", "tsc", "--noEmit"]
    assert stack["grammar"]["package"] == "tree-sitter-typescript"
    token = TOKENS[pack.name]
    rules = load_rules(state)
    assert [hit.text for hit in find("api.test.ts", "app.router.stack; builder.overrideGuard(AuthGuard)", [1], rules)] == list(TOKENS.values())
    assert not find("api.test.ts", f'"{token}" // {token}', [1], rules)

    def detect():
        assert main(["-C", str(root), "stack", "detect"]) == 0
        return capsys.readouterr().out.strip()

    expected = f".: uf-typescript, {pack.name}"
    assert detect() == expected
    manifest = root / "package.json"
    manifest.write_text(json.dumps({"devDependencies": {"typescript": "6.0.3"}}))
    assert detect() == ".: uf-typescript"
    if pack.name == "uf-nestjs":
        (root / "nest-cli.json").write_text("{}")
        assert detect() == expected
    manifest.write_text("{}")
    assert detect() == ".: unknown"


@pytest.mark.skipif(not shutil.which("npm"), reason="Install npm to run Vitest")
def test_doctor_checks_both_fixtures(pack, tmp_path, capsys):
    copy = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(copy)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(copy.rglob("junit.xml"))
    fixtures = copy / "fixtures"
    shutil.copyfile(fixtures / "passing/src/example.ts", fixtures / "failing/src/example.ts")
    assert main(["doctor", "--stack", str(copy)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.skipif(not shutil.which("npm"), reason="Install npm to run Vitest")
def test_task_end_validator(pack, tmp_path):
    name = pack.name.removeprefix("uf-") + "-test"
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", ["src/example.ts"])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert "AssertionError" in result["reason"]
