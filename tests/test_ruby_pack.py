import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
RUBY = PACKS / "uf-ruby"
RAILS = PACKS / "uf-rails"


@pytest.mark.parametrize("pack,expected", [(RUBY, "uf-ruby"), (RAILS, "uf-ruby, uf-rails")])
def test_detect_ruby_packs(tmp_path, capsys, pack, expected):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for layer in (RUBY, RAILS):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    rules = {rule["id"]: rule["pattern"] for rule in load_rules(state)}
    assert rules["rspec.have_received"] == "have_received"
    assert rules["rails.sign_in"] == "sign_in"


def require_bundle(pack):
    if not shutil.which("ruby") or not shutil.which("bundle"):
        pytest.skip("Install Ruby and Bundler to exercise the fixtures")
    gems = ["rspec", "rspec_junit_formatter", "rubocop"] if pack.name == "uf-ruby" else [
        "rails:~> 8.1", "minitest-ci", "brakeman",
    ]
    check = subprocess.run(
        ["ruby", "-e", 'ARGV.each { |spec| gem(*spec.split(":")) }', *gems],
        capture_output=True, text=True, check=False,
    )
    if check.returncode:
        pytest.skip(f"Install the gems for {pack.name}: {check.stderr}")


@pytest.mark.parametrize("pack,source", [
    (RUBY, "lib/price.rb"), (RAILS, "app/views/greetings/show.html.erb"),
])
def test_doctor_checks_both_fixtures(tmp_path, capsys, pack, source):
    require_bundle(pack)
    pack = shutil.copytree(pack, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("*.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing" / source, fixtures / "failing" / source)
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("pack,name,path,diagnostic", [
    (RUBY, "rubocop", "lib/price.rb", "Layout/SpaceAroundOperators"),
    (RAILS, "brakeman", "app/views/greetings/show.html.erb", "Cross-Site Scripting"),
])
def test_task_end_validator(tmp_path, pack, name, path, diagnostic):
    assert name in stacks.load(pack)["validators"]
    module = modules.load(pack / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    require_bundle(pack)
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(pack / "fixtures" / fixture, tmp_path / fixture)
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", [path])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
