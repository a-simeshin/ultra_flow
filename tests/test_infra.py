import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_profiles import uf

from ultra_flow import deny, infra, journal, profiles
from ultra_flow.cli import main

PLAN = Path(__file__).parent / "fixtures/infra/plan.json"
TEST = Path(__file__).resolve().parents[1] / "packs/uf-terraform/fixtures/passing/main.tftest.hcl"
ARGS = ["infra", "plan", "demo"]


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    state = tmp_path / ".ultra_flow"
    (state / "changes/demo").mkdir(parents=True)
    (state / "changes/demo/contract.json").write_text('{"schema_version":1}')
    (state / "config.toml").write_text('profile = "infra"\n')
    return state


def test_infra_profile(state):
    for name in ("main.tf", "main.tofu", ".terraform.lock.hcl", "run.sh", "Dockerfile", "service.yaml", "other.yml"):
        folder = Path(name + "-dir")
        folder.mkdir()
        (folder / name).write_text("apiVersion: v1\nkind: Service\n" if name == "service.yaml" else "")
    found = json.loads(uf("profile", "detect", "--json").stdout)
    assert found == {p.name: ["infra"] for p in Path.cwd().glob("*-dir") if p.name != "other.yml-dir"}
    patterns = profiles.deny_commands(state)
    for command in ("terraform destroy", "tofu apply", "tofu destroy", "kubectl apply", "kubectl delete", "helm upgrade"):
        assert deny.match(command, patterns)
    for command in ("terraform plan", "tofu plan", "kubectl diff", "helm diff"):
        assert not deny.match(command, patterns)


def test_human_plan_evidence(state):
    shutil.copyfile(TEST, "main.tftest.hcl")
    result = uf(*ARGS, "--from", PLAN)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "demo blast radius", "destroyed: 1", "  test.old", "replaced: 2", "  test.swap",
        "  module.web.test.server[0]", "changed: 1", "  test.edit", "created: 1", "  test.new",
        "warning: main.tftest.hcl is plan-only",
    ]
    evidence, = journal.read(state, "demo")
    assert evidence["resources"]["destroyed"] == ["test.old"]
    assert "private-value" not in json.dumps(evidence)


@pytest.mark.parametrize("command", ["command = apply", "", "variables { command = plan }", '# command = plan\n', 'variables { msg = "command = plan" }'])
def test_mixed_file_is_not_plan_only(tmp_path, command):
    path = tmp_path / "mixed.tftest.hcl"
    path.write_text(TEST.read_text() + 'run "second" {\n' + command + '\n}\n')
    assert not infra.plan_only(path)


@pytest.mark.parametrize("grant", ["", "false", '"true"'])
def test_no_live_plan_without_grant(state, monkeypatch, capsys, grant):
    if grant:
        (state / "config.toml").write_text(f"[infra]\nreadonly_credentials = {grant}\n")
    monkeypatch.setattr(infra, "live_plan", lambda root: pytest.fail("ran plan without read-only credentials"))
    assert main(ARGS) == 1
    assert "--from" in capsys.readouterr().err
    assert not journal.read(state, "demo")


@pytest.mark.parametrize("tool", ["terraform", "tofu"])
def test_granted_plan_uses_temporary_file(state, monkeypatch, tool):
    (state / "config.toml").write_text("[infra]\nreadonly_credentials = true\n")
    Path("main.tf" if tool == "terraform" else "main.tofu").touch()
    monkeypatch.setattr(shutil, "which", lambda name: name)
    calls = []

    def execute(argv, **kwargs):
        calls.append(argv)
        assert kwargs["cwd"] == state.parent
        if argv[1] == "plan":
            Path(argv[-1].removeprefix("-out=")).touch()
        return subprocess.CompletedProcess(argv, 0, PLAN.read_bytes())

    monkeypatch.setattr(subprocess, "run", execute)
    assert main([*ARGS, "--from", str(PLAN)]) == 0
    assert not calls
    assert main(ARGS) == 0
    saved = calls[1][-1]
    assert calls == [[tool, "plan", "-input=false", f"-out={saved}"], [tool, "show", "-json", saved]]
    assert not Path(saved).exists()


@pytest.mark.parametrize("plan", [{}, {"resource_changes": [{"address": "x", "change": {"actions": ["unknown"]}}]}])
def test_bad_plan_cannot_report_zero_changes(state, plan):
    Path("bad.json").write_text(json.dumps(plan))
    result = uf(*ARGS, "--from", "bad.json")
    assert result.returncode == 1
    assert not journal.read(state, "demo")

def test_profile_cannot_grant_credentials(state, monkeypatch):
    folder = state / "profiles/infra"
    folder.mkdir(parents=True)
    (folder / "profile.toml").write_text("[infra]\nreadonly_credentials = true\n")
    monkeypatch.setattr(infra, "live_plan", lambda root: pytest.fail("profile granted itself credentials"))
    assert main(ARGS) == 1
