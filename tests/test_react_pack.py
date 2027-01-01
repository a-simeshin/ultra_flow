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
REACT = PACKS / "uf-react"
NEXT = PACKS / "uf-nextjs"


@pytest.mark.parametrize("pack,expected", [(REACT, "uf-typescript, uf-react"), (NEXT, "uf-typescript, uf-nextjs, uf-react")])
def test_detect_framework_pack(pack, expected, tmp_path, capsys):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for layer in (PACKS / "uf-typescript", REACT, NEXT):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    assert main(["-C", str(root), "stack", "for", "src/example.tsx"]) == 0
    commands = json.loads(capsys.readouterr().out)["commands"]
    assert commands["lint"][-2:] == ["eslint", "."]
    assert commands["typecheck"][-2:] == ["tsc", "--noEmit"]
    rules = load_rules(state)
    hits = find("example.test.tsx", "vi.mock('x'); node.__reactFiber123; import router from 'next-router-mock'", [1], rules)
    assert [hit.text for hit in hits] == ["vi.mock", "__reactFiber123", "next-router-mock"]
    assert not find("example.test.tsx", "'other-next-router-mock'; // __reactFiber123", [1], rules)


@pytest.mark.parametrize("source", [REACT, NEXT])
def test_doctor_checks_both_fixtures(source, tmp_path, capsys):
    if not shutil.which("npm"):
        pytest.skip("Install npm to run Vitest")
    pack = shutil.copytree(source, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("junit.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing/src/example.tsx", fixtures / "failing/src/example.tsx")
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("pack,name,plugin,diagnostic", [
    (REACT, "react-hooks", "eslint-plugin-react-hooks@7.1.1", "react-hooks/rules-of-hooks"),
    (NEXT, "next-eslint", "eslint-config-next@16.5.3", "@next/next/no-img-element"),
])
def test_task_end_validator(pack, name, plugin, diagnostic, tmp_path):
    npm = shutil.which("npm")
    if not npm:
        pytest.skip("Install npm to run ESLint")
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    shutil.copyfile(pack / "fixtures/passing/package.json", tmp_path / "package.json")
    subprocess.run(
        [npm, "install", "--prefer-offline", "--ignore-scripts", "--no-audit", "--no-fund", "eslint@10.17.0", plugin],
        cwd=tmp_path, check=True, timeout=120,
    )
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", ["src/example.tsx"])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
