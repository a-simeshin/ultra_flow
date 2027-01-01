import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
TS, ANGULAR, VUE = (PACKS / name for name in ("uf-typescript", "uf-angular", "uf-vue"))


@pytest.mark.parametrize("pack,expected", [
    (TS, "uf-typescript"), (ANGULAR, "uf-typescript, uf-angular"),
    (VUE, "uf-typescript, uf-vue"), (None, "uf-typescript, uf-vue"),
])
def test_detect_framework(tmp_path, capsys, pack, expected):
    root = shutil.copytree((pack or TS) / "fixtures/passing", tmp_path / "project")
    if pack is None:
        (root / "package.json").write_text('{"dependencies":{"nuxt":"4","typescript":"6"}}')
    state = root / ".ultra_flow"
    state.mkdir()
    for layer in (TS, ANGULAR, VUE):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    source = "vi.mock('x'); fixture.componentInstance; wrapper.vm; // shallowMount()"
    assert [hit.text for hit in find("cart.spec.ts", source, [1], load_rules(state))] == [
        "vi.mock", "fixture.componentInstance", "wrapper.vm",
    ]


@pytest.mark.parametrize("pack", [ANGULAR, VUE])
def test_doctor_checks_both_fixtures(tmp_path, capsys, pack):
    if not shutil.which("npm"):
        pytest.skip("Install npm to run Vitest")
    if pack == ANGULAR:
        for folder in (pack / "fixtures").iterdir():
            workspace = json.loads((folder / "angular.json").read_text())
            target = workspace["projects"]["cart"]["architect"]["test"]
            config = target["options"]["runnerConfig"]
            assert (folder / config).is_file()
            assert f"--config {config}" in json.loads((folder / "package.json").read_text())["scripts"]["test"]
    pack = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("junit.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing/src/price.ts", fixtures / "failing/src/price.ts")
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.fixture(scope="module")
def project(request, tmp_path_factory):
    npm = shutil.which("npm")
    if not npm:
        pytest.skip("Install npm to exercise real framework diagnostics")
    pack = request.param
    root = tmp_path_factory.mktemp(pack.name)
    shutil.copyfile(pack / "fixtures/passing/package.json", root / "package.json")
    subprocess.run([npm, "install", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=root, check=True, timeout=120)
    return pack, root


def validate(pack, folder, name, path):
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    request = protocol.request(module, {"kind": "task_end"}, folder, None, None, "block", [path])
    return protocol.call(module, request, folder, strict=True)


@pytest.mark.parametrize("project", [ANGULAR, VUE], indirect=True, scope="module")
def test_task_end_validators(project):
    pack, root = project
    if pack == ANGULAR:
        path = "src/cart.html"
        checks = {"angular-eslint": "@angular-eslint/template/eqeqeq", "angular-prettier": path, "ngc": "missing"}
    else:
        path = "src/CartTotal.vue"
        checks = {"vue-eslint": "vue/require-v-for-key", "vue-prettier": path, "vue-tsc": "missing"}
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        folder = shutil.copytree(pack / "fixtures" / fixture, root / fixture)
        for name, diagnostic in checks.items():
            result = validate(pack, folder, name, path)
            assert result["verdict"] == want, result
            if want == "fail":
                assert diagnostic in result["reason"].replace("\\", "/"), result


@pytest.mark.parametrize("project", [VUE], indirect=True, scope="module")
def test_vue_scripts(project):
    pack, root = project
    (root / "Cart.vue").write_text("""<template><!-- <script>ignored</script> --></template>
<script lang="ts">// module
export const id = 1
</script>
<script setup lang="ts">
/* setup */
const title: string = '// text' // trailing
</script>
<style>/* ignored */</style>""")
    result = validate(pack, root, "vue-scripts", "Cart.vue")
    assert result["verdict"] == "pass", result
    assert "template comments are not scanned" in result["context"]
    report, = result["findings"]
    assert report["b1"] == [3, 7]
    assert [(item["line"], item["text"]) for item in report["b11"]] == [
        (2, "// module"), (6, "/* setup */"), (7, "// trailing"),
    ]
