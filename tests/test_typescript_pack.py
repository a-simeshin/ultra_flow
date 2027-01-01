import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACK = Path(__file__).resolve().parents[1] / "packs/uf-typescript"


def test_detect_typescript_pack(tmp_path, capsys):
    root = shutil.copytree(PACK / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    assert main(["-C", str(root), "pack", "add", str(PACK)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == ".: uf-typescript"
    source = "page.waitForTimeout(1); setTimeout(fn, 1); jest.mock('a'); vi.mock('b'); console.log(1)"
    for path in ("example.test.ts", "example.test.tsx"):
        hits = find(path, source, [1], load_rules(state))
        assert [hit.text for hit in hits] == ["waitForTimeout", "setTimeout", "jest.mock", "vi.mock", "console.log"]
        assert not find(path, "resetTimeout(); 'jest.mock'; // console.log(1)", [1], load_rules(state))


def test_doctor_checks_both_fixtures(tmp_path, capsys):
    if not shutil.which("npm"):
        pytest.skip("Install npm to run Vitest")
    pack = shutil.copytree(PACK, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("junit.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing/src/example.ts", fixtures / "failing/src/example.ts")
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.fixture(scope="module", params=[6, 7])
def project(request, tmp_path_factory):
    npm = shutil.which("npm")
    if not npm:
        pytest.skip("Install npm to exercise real TypeScript diagnostics")
    root = tmp_path_factory.mktemp(f"ts{request.param}")
    package = json.loads((PACK / "fixtures/passing/package.json").read_text())
    if request.param == 7:
        package["devDependencies"] = {"typescript": "7.1.2", "@biomejs/biome": "2.6.12", "prettier": "3.10.3"}
    (root / "package.json").write_text(json.dumps(package))
    subprocess.run([npm, "install", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=root, check=True, timeout=120)
    return root, request.param


@pytest.mark.parametrize("name,diagnostic", [("eslint", "@typescript-eslint/no-explicit-any"), ("tsc", "TS2322"), ("prettier", "src/example.ts")])
def test_task_end_validator(project, name, diagnostic):
    root, major = project
    assert name in stacks.load(PACK)["validators"]
    module = modules.load(PACK / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    if name == "eslint" and major == 7:
        diagnostic = "lint/suspicious/noExplicitAny"
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        folder = shutil.copytree(PACK / "fixtures" / fixture, root / name / fixture)
        request = protocol.request(module, {"kind": "task_end"}, folder, None, None, "block", ["src/example.ts"])
        result = protocol.call(module, request, folder, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"].replace("\\", "/")
