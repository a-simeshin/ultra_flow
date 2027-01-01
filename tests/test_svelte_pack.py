import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACK = Path(__file__).resolve().parents[1] / "packs/uf-svelte"
BASE = PACK.with_name("uf-typescript")


@pytest.mark.parametrize("dependency", ["svelte", "@sveltejs/kit", None])
def test_detect_svelte_pack(tmp_path, capsys, dependency):
    root = shutil.copytree(PACK / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    if dependency != "svelte":
        deps = {dependency: "*"} if dependency else {}
        (root / "package.json").write_text(json.dumps({"dependencies": deps}))
    for layer in (BASE, PACK):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    expected = "uf-typescript, uf-svelte" if dependency else "uf-typescript"
    assert capsys.readouterr().out.strip() == f".: {expected}"
    source = "import 'svelte/internal/client'; vi.mock('service')"
    hits = find("example.test.ts", source, [1], load_rules(state))
    assert [hit.text for hit in hits] == ["svelte/internal", "vi.mock"]
    assert not find("example.test.ts", "import 'svelte/internals-helper'", [1], load_rules(state))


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
    shutil.copyfile(fixtures / "passing/src/Label.svelte", fixtures / "failing/src/Label.svelte")
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    npm = shutil.which("npm")
    if not npm:
        pytest.skip("Install npm to exercise real Svelte diagnostics")
    root = tmp_path_factory.mktemp("svelte")
    shutil.copyfile(PACK / "fixtures/passing/package.json", root / "package.json")
    subprocess.run([npm, "run", "pretest"], cwd=root, check=True, timeout=120)
    return root


@pytest.mark.parametrize("name,diagnostic", [("svelte-eslint", "svelte/no-at-html-tags"), ("svelte-check", "not assignable")])
def test_task_end_validator(project, name, diagnostic):
    assert name in stacks.load(PACK)["validators"]
    module = modules.load(PACK / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        folder = shutil.copytree(PACK / "fixtures" / fixture, project / name / fixture)
        request = protocol.request(module, {"kind": "task_end"}, folder, None, None, "block", ["src/Label.svelte"])
        result = protocol.call(module, request, folder, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
