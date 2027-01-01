import json
import subprocess

import pytest

NAME = "demo-k3f9"


def uf(tmp, *args, stdin=""):
    return subprocess.run(["uf", "-C", str(tmp / "proj"), "review", *args], input=stdin, capture_output=True, text=True, check=False)


def record(tmp, model, verdict, findings="No findings."):
    return uf(tmp, "record", NAME, "--model", model, "--verdict", verdict, "--findings", "-", stdin=findings)


def status(tmp):
    r = uf(tmp, "status", NAME, "--json")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.fixture
def two(tmp, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "home/.config"))
    subprocess.run(["uf", "-C", str(tmp / "proj"), "config", "set", "review.models", '["opus", "sonnet"]',
                    "--runtime", "claude-code"], check=True)
    return tmp


def test_pass_needs_every_configured_model(two):
    assert record(two, "opus", "PASS").returncode == 0
    assert status(two)["verdict"] == "pending"
    record(two, "sonnet", "PASS")
    s = status(two)
    assert s["verdict"] == "PASS" and s["cycle"] == 1 and [m["model"] for m in s["models"]] == ["opus", "sonnet"]
    text = (two / f"proj/.ultra_flow/changes/{NAME}/review.md").read_text()
    assert "## opus (cycle 1)" in text and "Verdict: PASS" in text and "Plan hash: " in text


def test_one_fail_of_two_fails(two):
    record(two, "opus", "PASS")
    record(two, "sonnet", "FAIL", "1. The plan skips the migration.")
    assert status(two)["verdict"] == "FAIL"
    assert "1. The plan skips the migration." in (two / f"proj/.ultra_flow/changes/{NAME}/review.md").read_text()


def test_editing_the_plan_makes_the_review_stale(two):
    record(two, "opus", "PASS")
    record(two, "sonnet", "PASS")
    contract = two / f"proj/.ultra_flow/changes/{NAME}/contract.json"
    contract.write_text(contract.read_text().replace('"XS"', '"S"'))
    assert status(two)["verdict"] == "stale"


def test_a_third_cycle_is_refused(two):
    assert record(two, "sonnet", "FAIL").returncode == 0
    assert record(two, "sonnet", "FAIL").returncode == 0  # the revision cycle
    s = status(two)
    assert s["cycle"] == 2 and s["verdict"] == "unresolved"
    r = record(two, "sonnet", "PASS")
    assert r.returncode == 1 and "unresolved" in r.stderr and "to the human" in r.stderr


def test_without_configured_models_the_recorded_ones_decide(tmp):
    record(tmp, "opus", "PASS")
    assert status(tmp)["verdict"] == "PASS"
    assert uf(tmp, "status", "nope").returncode == 1


def _approval(tmp):
    from ultra_flow import approval

    return approval.read(tmp / "proj/.ultra_flow", NAME)


def test_auto_mode_and_a_pass_review_approve_automatically(tmp):
    from test_auto import typed

    typed(tmp, f"/ultra_flow:auto {NAME}")
    r = record(tmp, "opus", "PASS")
    assert r.returncode == 0 and f"APPROVED {NAME} (auto)" in r.stdout, r.stderr
    a = _approval(tmp)
    assert a["status"] == "approved" and a["by"] == "auto" and a["hash"] and a["authorized_by"] == f"/ultra_flow:auto {NAME}"


def test_auto_mode_and_a_fail_review_do_not_approve(tmp):
    from test_auto import typed

    typed(tmp, f"/ultra_flow:auto {NAME}")
    r = record(tmp, "opus", "FAIL", "The plan misses tests.")
    assert r.returncode == 0 and "APPROVED" not in r.stdout
    assert _approval(tmp) is None


def test_a_pass_review_without_auto_mode_does_not_approve(tmp):
    r = record(tmp, "opus", "PASS")
    assert r.returncode == 0 and "APPROVED" not in r.stdout
    assert _approval(tmp) is None
