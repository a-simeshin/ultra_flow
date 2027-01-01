import shutil
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
RUST = PACKS / "uf-rust"
TOKIO = PACKS / "uf-tokio"


@pytest.mark.parametrize("pack,expected", [(RUST, "uf-rust"), (TOKIO, "uf-rust, uf-tokio")])
def test_detect_rust_packs(tmp_path, capsys, pack, expected):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for layer in (RUST, TOKIO):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    rules = load_rules(state)
    source = "fn test() { value.unwrap(); std::thread::sleep(delay); }"
    assert [hit.id for hit in find("tests/example.rs", source, [1], rules)] == ["unwrap", "std::thread::sleep"]
    assert not find("tests/example.rs", 'x.unwrap_or(0); asleep(); "sleep()"; // x.unwrap()', [1], rules)


@pytest.mark.parametrize("pack,source", [(RUST, "src/lib.rs"), (TOKIO, "tests/update.rs")])
def test_doctor_checks_both_fixtures(tmp_path, capsys, pack, source):
    if not shutil.which("cargo-nextest"):
        pytest.skip("Install cargo-nextest to exercise JUnit reports")
    pack = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("junit.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing" / source, fixtures / "failing" / source)
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("pack,name,path,diagnostic", [
    (RUST, "clippy", "src/lib.rs", "bool_comparison"),
    (RUST, "cargo-deny", "Cargo.toml", "license is not explicitly allowed"),
    (TOKIO, "tokio-clippy", "tests/update.rs", "await_holding_lock"),
])
def test_task_end_validator(tmp_path, pack, name, path, diagnostic):
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    tool = "cargo-deny" if name == "cargo-deny" else "cargo-clippy"
    if not shutil.which(tool):
        pytest.skip(f"Install {tool} to exercise its real diagnostics")
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", [path])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
