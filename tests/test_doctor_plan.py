import json
import subprocess

import pytest

from ultra_flow import commands, doctor_plan


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.delenv("ULTRA_FLOW", raising=False)
    root = tmp_path / "project"
    directory = root / ".ultra_flow"
    directory.mkdir(parents=True)
    (directory / "principles.toml").write_text('[principles.A5]\nenabled = false\n[principles.A6]\nmode = "off"\n')
    (directory / "config.toml").write_text('[[paths]]\nglob = "**"\nprofile = "software"\ncheck.fast = ["python", "-V"]\n')
    return root


def uf(root, *args, code=0):
    result = subprocess.run(["uf", "-C", root, *args], capture_output=True, encoding="utf-8", check=False)
    assert result.returncode == code, (result.stdout, result.stderr)
    return result.stdout


def plan(root, *args, code=1):
    output = uf(root, "doctor", "--plan", "--json", *args, code=code)
    return {i["id"]: i for i in json.loads(output)["items"]}


def test_missing_full_then_recheck_and_regression(project, tmp_path):
    item = plan(project)["A1"]
    assert item["part"] == "install" and "check.full" in item["why"]
    assert ".ultra_flow/config.toml" in item["command"] and item["check_command"] == "uf doctor --plan"
    assert "[A1]" in uf(project, "next")
    config = project / ".ultra_flow/config.toml"
    original = config.read_text()
    config.write_text(original + 'check.full = ["python", "-V"]\n')
    assert plan(project, code=0)["A1"]["part"] == "ready"
    cache, = (tmp_path / "cache/ultra_flow/plan").glob("*.json")
    assert "A1" in json.loads(cache.read_text(encoding="utf-8"))["done"]
    assert "[A1]" not in uf(project, "next")
    config.write_text(original)
    assert plan(project)["A1"]["part"] == "install"
    assert "[A1]" in uf(project, "next")


def test_dismiss_is_persistent_and_scoped(project, tmp_path):
    plan(project)
    assert "[A1]" in uf(project, "next")
    assert "A1" not in plan(project, "--dismiss", "A1")
    assert "A1" not in plan(project)
    assert "[A1]" not in uf(project, "next")
    other = tmp_path / "other"
    project.rename(other)
    assert "A1" in plan(other)


def test_profile_and_ci(project):
    uf(project, "profile", "set", "tasks", "UI checks")
    uf(project, "profile", "set", "repositories.forge", "GitLab")
    items = plan(project)
    assert items["playwright"]["command"] == "npx playwright install"
    assert items["playwright"]["for_task"] == "UI checks"
    assert "glab" in items and "gh" not in items
    assert items["ci"]["part"] == "install"
    (project / ".gitlab-ci.yml").write_text("test:\n  script:\n    - uf ci\n")
    assert plan(project)["ci"]["part"] == "ready"
    assert "[ci]" not in uf(project, "next")


def test_admin_never_offered_in_home(project, monkeypatch, capsys):
    monkeypatch.setattr(doctor_plan.profile_cli, "answers", lambda: {
        "sources.kind": ["offline"], "env.os": "Windows", "repositories.forge": "github"})
    monkeypatch.setattr(doctor_plan.doctor_platform, "_run", lambda *args: None)
    assert commands.main(["-C", str(project), "doctor", "--plan", "--json"]) == 1
    items = json.loads(capsys.readouterr().out)["items"]
    admin = [i for i in items if i["needs_admin"]]
    assert {"uv", "gh"} <= {i["id"] for i in admin}
    assert not any(i["can_run_in_home"] for i in admin)
    assert commands.main(["-C", str(project), "doctor", "--plan"]) == 1
    out = capsys.readouterr().out
    assert "needs admin: ask IT" in out and "Say yes" not in out
    assert "Check: uf doctor --plan" in out and "1. [A1]" in out


@pytest.mark.parametrize(("system", "installer"), [("Windows", "install.ps1"), ("Linux", "install.sh")])
def test_home_offer_requires_public_source(project, monkeypatch, system, installer):
    monkeypatch.setattr(doctor_plan.doctor_platform, "_run", lambda *args: None)
    from ultra_flow.project import find

    answers = {"env.os": system, "repositories.forge": "github"}
    uv, gh, ci = doctor_plan._tools(find(project), answers, str)
    assert not uv["can_run_in_home"]
    answers["sources.kind"] = ["public"]
    uv, gh, ci = doctor_plan._tools(find(project), answers, str)
    assert installer in uv["command"] and uv["can_run_in_home"]
    assert gh["needs_admin"] and not gh["can_run_in_home"]
    assert ci["part"] == "install"
    workflows = project / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "checks.yaml").write_text("steps:\n  - run: uf ci\n")
    assert list(doctor_plan._tools(find(project), answers, str))[-1]["part"] == "ready"
