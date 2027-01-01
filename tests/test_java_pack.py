import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import fake_tool

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACK = Path(__file__).resolve().parents[1] / "packs/uf-java"


@pytest.mark.parametrize("marker", stacks.load(PACK)["detect"]["markers"])
def test_detect_java_pack(tmp_path, capsys, marker):
    root = tmp_path / "project"
    state = root / ".ultra_flow"
    state.mkdir(parents=True)
    (root / marker).touch()
    assert main(["-C", str(root), "pack", "add", str(PACK)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == ".: uf-java"
    source = "Thread.sleep(1); Mockito.verify(x); field.setAccessible(true); System.out.println(x);"
    hits = find("ExampleTest.java", source, [1], load_rules(state))
    assert [hit.text for hit in hits] == ["Thread.sleep", "Mockito", "verify(", "setAccessible", "System.out"]
    assert not find("ExampleTest.java", 'log("System.out"); // verify(x)', [1], load_rules(state))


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
    source = "src/main/java/Addition.java"
    shutil.copyfile(fixtures / "passing" / source, fixtures / "failing" / source)
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("build", ["pom.xml", "build.gradle", "build.gradle.kts"])
def test_task_end_validators(tmp_path, build):
    maven = build == "pom.xml"
    wrapper = fake_tool(tmp_path / ("mvnw" if maven else "gradlew"),
                        'print("diagnostic", *sys.argv[1:]); sys.exit(int(os.path.isfile("fail")))')
    if not maven:
        wrapper.with_suffix(".cmd").rename(wrapper.with_suffix(".bat"))
    if maven:
        manifest = """<project xmlns="http://maven.apache.org/POM/4.0.0"><build><plugins>
        <plugin><artifactId>spotless-maven-plugin</artifactId></plugin>
        <plugin><artifactId>maven-pmd-plugin</artifactId></plugin>
        <plugin><artifactId>jacoco-maven-plugin</artifactId>
          <executions><execution><goals><goal>check</goal></goals></execution></executions></plugin>
        <plugin><artifactId>ossindex-maven-plugin</artifactId></plugin>
        <plugin><artifactId>maven-checkstyle-plugin</artifactId></plugin>
        <plugin><artifactId>maven-compiler-plugin</artifactId>
          <configuration><compilerArgs><arg>-Xplugin:ErrorProne</arg></compilerArgs></configuration></plugin>
        <!-- <plugin><artifactId>spotbugs-maven-plugin</artifactId></plugin> -->
        </plugins></build><dependencies><dependency><artifactId>archunit-junit5</artifactId>
        </dependency></dependencies></project>"""
        goals = ["spotless:check", "pmd:check", "test-compile", "verify", "ossindex:audit"]
    else:
        manifest = """plugins {
            id("com.diffplug.spotless")
            pmd
            jacoco
            id("net.ltgt.errorprone")
            id("org.sonatype.gradle.plugins.scan")
            id("com.github.spotbugs") apply false
            // id("com.github.spotbugs")
        }
        apply(plugin = "checkstyle")
        dependencies { testImplementation("com.tngtech.archunit:archunit-junit5:1.0") }"""
        if build == "build.gradle":
            manifest = manifest.replace("pmd", "id 'pmd'").replace("jacoco", "id 'jacoco'").replace(
                'apply(plugin = "checkstyle")', "apply plugin: 'checkstyle'")
        goals = ["spotlessCheck", "pmdMain pmdTest", "testClasses", "test jacocoTestCoverageVerification", "ossIndexAudit"]
    (tmp_path / build).write_text(manifest)
    detected = json.loads(subprocess.check_output(
        [sys.executable, PACK / "modules/validate.py", "--detect"], cwd=tmp_path))
    validators = stacks.load(PACK)["validators"]
    assert set(detected) == {*validators, "archunit", "errorprone", "checkstyle"}
    for name, goal in zip(validators, goals, strict=True):
        module = modules.load(PACK / "modules" / name / "module.toml")
        assert module.events == ("task_end",)
        request = protocol.request(module, {"kind": "task_end"}, tmp_path, None, None, "block", ["Example.java"])
        assert protocol.call(module, request, tmp_path, strict=True)["verdict"] == "pass"
        flag = tmp_path / "fail"
        flag.touch()
        result = protocol.call(module, request, tmp_path, strict=True)
        assert result["verdict"] == "fail"
        assert result["reason"] == "diagnostic " + ("-q " if maven else "") + goal
        flag.unlink()


def test_report_only_jacoco_does_not_run_verify(tmp_path):
    module = modules.load(PACK / "modules/jacoco/module.toml")
    request = protocol.request(module, {"kind": "task_end"}, tmp_path, None, None, "block", ["pom.xml"])
    (tmp_path / "pom.xml").write_text("""<project><build><plugins>
        <plugin><artifactId>jacoco-maven-plugin</artifactId>
        <executions><execution><goals><goal>report</goal></goals></execution></executions></plugin>
        </plugins></build></project>""")
    missing = protocol.call(module, request, tmp_path, strict=True)
    assert missing["verdict"] == "fail" and "Missing project wrapper" in missing["reason"]
    fake_tool(tmp_path / "mvnw", "sys.exit(1)")
    result = protocol.call(module, request, tmp_path, strict=True)
    assert result["verdict"] == "pass" and "No configured jacoco check" in result["reason"]
