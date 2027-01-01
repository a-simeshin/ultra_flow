import shutil
from pathlib import Path

import pytest
from conftest import fake_tool

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACK = Path(__file__).resolve().parents[1] / "packs/uf-spring-boot"


def test_detect_spring_boot_pack(tmp_path, capsys):
    root = shutil.copytree(PACK / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for pack in (PACK.with_name("uf-java"), PACK):
        assert main(["-C", str(root), "pack", "add", str(pack)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == ".: uf-java, uf-spring-boot"
    (root / "application.properties").unlink()
    (root / "pom.xml").write_text("<project/>")
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == ".: uf-java"
    source = """class OrderTest {
        @MockBean OrderRepository orders;
        @MockitoBean ItemRepository items;
        String note = "@MockBean"; // @MockitoBean
        @Autowired OrderRepository real;
    }"""
    hits = find("OrderTest.java", source, range(1, 7), load_rules(state))
    assert [(hit.text, hit.line) for hit in hits] == [("MockBean", 2), ("MockitoBean", 3)]


@pytest.mark.skipif(not shutil.which("javac"), reason="The fixture requires a JDK")
def test_doctor_checks_both_fixtures(tmp_path, capsys):
    pack = shutil.copytree(PACK, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("target"))
    fixtures = pack / "fixtures"
    source = "src/main/java/example/Order.java"
    shutil.copyfile(fixtures / "passing" / source, fixtures / "failing" / source)
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("build", ["pom.xml", "build.gradle", "build.gradle.kts"])
def test_task_end_validator(tmp_path, build):
    assert "archunit" in stacks.load(PACK)["validators"]
    module = modules.load(PACK / "modules/archunit/module.toml")
    assert module.events == ("task_end",)
    request = protocol.request(module, {"kind": "task_end"}, tmp_path, None, None, "block", ["Order.java"])
    maven = build == "pom.xml"
    if maven:
        manifest = (PACK / "fixtures/passing/pom.xml").read_text()
        disabled = manifest.replace("com.tngtech.archunit", "example")
    else:
        manifest = 'dependencies { testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1") }'
        disabled = "// " + manifest
    (tmp_path / build).write_text(disabled)
    result = protocol.call(module, request, tmp_path, strict=True)
    assert result["verdict"] == "pass" and "No direct ArchUnit" in result["reason"]
    (tmp_path / build).write_text(manifest)
    missing = protocol.call(module, request, tmp_path, strict=True)
    assert missing["verdict"] == "fail" and "Missing project wrapper" in missing["reason"]
    wrapper = fake_tool(tmp_path / ("mvnw" if maven else "gradlew"),
                        'print("diagnostic", *sys.argv[1:]); sys.exit(int(os.path.isfile("fail")))')
    if not maven:
        wrapper.with_suffix(".cmd").rename(wrapper.with_suffix(".bat"))
    assert protocol.call(module, request, tmp_path, strict=True)["verdict"] == "pass"
    (tmp_path / "fail").touch()
    result = protocol.call(module, request, tmp_path, strict=True)
    assert result["verdict"] == "fail"
    assert result["reason"] == ("diagnostic -q test" if maven else "diagnostic test")
