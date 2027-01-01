import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ultra_flow import junit, modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
C = PACKS / "uf-c"
CPP = PACKS / "uf-cpp"


@pytest.mark.parametrize("pack,call", [(C, "usleep"), (CPP, "std::this_thread::sleep_for")])
def test_detect_pack(tmp_path, capsys, pack, call):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    assert main(["-C", str(root), "pack", "add", str(pack)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {pack.name}"
    rules = load_rules(state)
    path = f"tests/test_example.{pack.name[3:]}"
    source = f'void test() {{ {call}(1); }}'
    assert [hit.id for hit in find(path, source, [1], rules)] == [call.split("::")[-1]]
    assert not find(path, f'void test() {{ asleep(); "{call}()"; }} // {call}()', [1], rules)


@pytest.mark.parametrize("pack", [C, CPP])
def test_doctor_checks_both_fixtures(tmp_path, capsys, pack):
    if not shutil.which("cmake"):
        pytest.skip("Install CMake to exercise CTest reports")
    source = f"src/example.{pack.name[3:]}"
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


@pytest.mark.parametrize("pack", [C, CPP])
@pytest.mark.parametrize("tool,diagnostic", [
    ("clang-format", "clang-format-violations"),
    ("clang-tidy", "clang-analyzer-core.NullDereference"),
    ("cppcheck", "nullPointer"),
    ("sanitizers", "runtime error: load of null pointer"),
])
def test_task_end_validator(tmp_path, pack, tool, diagnostic):
    language = pack.name[3:]
    name = f"{language}-{tool}"
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    if not shutil.which("cmake") or (tool != "sanitizers" and not shutil.which(tool)):
        pytest.skip(f"Install CMake and {tool} to exercise real diagnostics")
    if sys.platform == "win32" and tool == "sanitizers":
        pytest.skip("The default MSVC toolchain lacks UndefinedBehaviorSanitizer")
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        if tool in ("clang-tidy", "cppcheck"):
            subprocess.run(stacks.load(pack)["commands"]["bootstrap"], cwd=root, check=True)
            if not (root / "build/compile_commands.json").is_file():
                pytest.skip("Select a Makefile or Ninja generator for the compilation database")
        if tool == "sanitizers" and fixture == "failing":
            # Exercise the bad pointer only in the instrumented build.
            test = root / f"tests/test_example.{language}"
            test.write_text(test.read_text().replace("increment(1) != 2", "increment(-1) != 0"))
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", [f"src/example.{language}"])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]


def test_meson_junit(tmp_path):
    if not shutil.which("meson") or not shutil.which("ninja"):
        pytest.skip("Install Meson and Ninja to exercise Meson reports")
    for fixture, failures in (("passing", 0), ("failing", 1)):
        root = shutil.copytree(C / "fixtures" / fixture, tmp_path / fixture)
        subprocess.run(["meson", "setup", "build"], cwd=root, check=True)
        result = subprocess.run(["meson", "test", "-C", "build"], cwd=root, check=False)
        assert bool(result.returncode) == bool(failures)
        report = junit.parse(root / "build/meson-logs/testlog.junit.xml")
        assert (report.executed, report.failed) == (1, failures)
