import pytest
import test_gate_b1
from test_b1_count import commit, write
from test_gate_b1 import CHANGE, uf
from test_gate_b5 import plan

from ultra_flow import modules
from ultra_flow.gates import b6
from ultra_flow.modules import testing
from ultra_flow.principles.registry import PRINCIPLES

repo = test_gate_b1.repo
DESIGN = f"openspec/changes/{CHANGE}/design.md"
DECISION = "## Dependencies\n- requests 2.32 https://requests.readthedocs.io/\n"


@pytest.fixture
def addition(repo):
    plan(repo, file="pyproject.toml")
    commit(repo)
    write(repo, "pyproject.toml", '[project]\ndependencies = ["requests>=2.32"]\n')
    return repo


def test_reject_undocumented(addition):
    result = uf(addition, "scope", CHANGE)
    assert result.returncode == 1
    assert "B6:" in result.stdout and "## Dependencies" in result.stdout and "requests" in result.stdout


def test_documented(addition):
    write(addition, DESIGN, DECISION)
    result = uf(addition, "scope", CHANGE)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("radar", ["requests", "hold: requests", "requests hold\nother adopt"])
def test_hold(addition, radar):
    write(addition, DESIGN, DECISION)
    write(addition, ".ultra_flow/config.toml", '[b6]\ntech_radar = "radar.txt"\n')
    write(addition, "radar.txt", radar)
    result = uf(addition, "scope", CHANGE)
    assert result.returncode == 1 and "tech radar hold: requests" in result.stdout


@pytest.mark.parametrize("entry", ["requests 2.32", "requests https://docs.org/2.32",
                                   "other-requests 2.32 http://docs.org", "## Other\nrequests 2.32 http://docs.org"])
def test_incomplete_decision(addition, entry):
    write(addition, DESIGN, "## Dependencies\n" + entry)
    assert "requests" in b6.check(addition, CHANGE, {})["reason"]


@pytest.mark.parametrize(("path", "text", "pkg"), [
    ("pom.xml", ('<project xmlns="urn:maven"><dependencies><dependency><artifactId>jackson</artifactId>'
                '</dependency></dependencies></project>'), "jackson"),
    ("build.gradle", "dependencies { implementation 'org.example:core:1.0' }", "core"),
    ("build.gradle.kts", 'testImplementation("org.example:core:1.0")', "core"),
    ("package.json", '{"devDependencies":{"@team/lib":"1"}}', "@team/lib"),
    ("pyproject.toml", '[project.optional-dependencies]\ntest = ["pytest[extra]>=8"]', "pytest"),
    ("requirements-dev.txt", "-r requirements.txt\nrequests[socks]==2.32", "requests"),
    ("Cargo.toml", '[dependencies]\nserde = {version = "1"}', "serde"),
    ("go.mod", "module demo\nrequire (\n example.org/mod v1.2.3 // indirect\n)", "example.org/mod"),
    ("Gemfile", 'gem "rails", "~> 8"', "rails"),
    ("composer.json", '{"require":{"vendor/lib":"^1", "php":"8"}}', "vendor/lib"),
    ("App.csproj", '<Project><ItemGroup><PackageReference Include="My.Lib" Version="1"/></ItemGroup></Project>', "My.Lib"),
])
def test_manifest(repo, path, text, pkg):
    write(repo, "nested/" + path, text)
    assert pkg in b6.check(repo, CHANGE, {})["reason"]
    write(repo, DESIGN, f"## Dependencies\n| {pkg} | 1.0 | http://docs.org |\n")
    assert b6.check(repo, CHANGE, {}) == {"verdict": "pass"}


def test_missing_radar_fails_closed(addition):
    write(addition, DESIGN, DECISION)
    write(addition, ".ultra_flow/config.toml", '[b6]\ntech_radar = "missing.txt"\n')
    assert "cannot read tech radar" in b6.check(addition, CHANGE, {})["reason"]


def test_only_new_names_since_contract_base(repo):
    write(repo, "package.json", '{"dependencies":{"old":"1"}}')
    base = commit(repo)
    write(repo, "package.json", '{"dependencies":{"old":"2","first":"1","second":"2","third":"3"}}')
    write(repo, DESIGN, "## Dependencies\nfirst 1 https://example.org\n")
    commit(repo)
    result = b6.check(repo, CHANGE, {"base_sha": base})
    assert result["reason"].endswith("second, third")


def test_version_edit_still_needs_heading(repo):
    write(repo, "requirements.txt", "requests==2.31\n")
    commit(repo)
    write(repo, "requirements.txt", "requests==2.32\n")
    assert "## Dependencies" in b6.check(repo, CHANGE, {})["reason"]
    write(repo, DESIGN, "## Dependencies\n")
    assert b6.check(repo, CHANGE, {}) == {"verdict": "pass"}


def test_lock_only_and_deletion(repo):
    write(repo, "requirements.txt", "requests\nother\n")
    commit(repo)
    write(repo, "requirements.txt", "requests\n")
    write(repo, "package-lock.json", "{}")
    write(repo, ".ultra_flow/uf.lock", "# updated\n")
    assert b6.check(repo, CHANGE, {}) == {"verdict": "pass"}


@pytest.mark.parametrize(("path", "text"), [("packs/demo/pack.toml", 'name = "demo"'), ("requirements.txt", "uf-java==1")])
def test_pack_needs_changed_lock(repo, path, text):
    write(repo, ".ultra_flow/uf.lock", "# old\n")
    commit(repo)
    write(repo, path, text)
    write(repo, DESIGN, "## Dependencies\nuf-java 1 https://example.org\n")
    assert ".ultra_flow/uf.lock" in b6.check(repo, CHANGE, {})["reason"]
    write(repo, ".ultra_flow/uf.lock", '[[packs]]\nname = "uf-java"\n')
    assert b6.check(repo, CHANGE, {}) == {"verdict": "pass"}


def test_b6_module():
    module = modules.discover()["b6"]
    assert module.default_mode == next(p.default_mode for p in PRINCIPLES if p.id == "B6")
    assert testing.run(module) == []
