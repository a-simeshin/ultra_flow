import json
import subprocess
from pathlib import Path

import pytest

from ultra_flow import approval

EVENTS = Path(__file__).parent / "codex"


def approve(tmp):
    state = tmp / "proj/.ultra_flow"
    approval.request(state, "demo-k3f9")
    approval.record(state, "demo-k3f9", "command", "test")


def hook(tmp, scenario, patch=None):
    text = (EVENTS / f"{scenario}-PreToolUse.json").read_text()
    payload = json.loads(text.replace("@TMP@", json.dumps(str(tmp))[1:-1]))
    if patch is not None:
        payload["tool_input"] = {"command": patch}
    result = subprocess.run(["uf", "hook", "codex", "PreToolUse"], input=json.dumps(payload), text=True, capture_output=True, check=True)
    if result.stdout:
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        assert decision["permissionDecision"] == "deny"
        return decision["permissionDecisionReason"]
    return ""


@pytest.mark.parametrize("scenario", ["S1", "S5"])
def test_denies_outside_files(tmp, scenario):
    approve(tmp)
    assert "outside Files" in hook(tmp, scenario)


def test_checks_approval(tmp):
    assert "not approved" in hook(tmp, "S3")
    approve(tmp)
    assert not hook(tmp, "S3")


@pytest.mark.parametrize("header", ["*** Delete File: ", "*** Move to: ", "*** Update File: ", "*** Add File: "])
def test_checks_every_target(tmp, header):
    approve(tmp)
    assert not hook(tmp, "S3")  # warm the fast path
    patch = f"*** Begin Patch\n*** Update File: src/allowed.txt\n{header}src/forbidden.txt\n*** End Patch"
    assert "outside Files" in hook(tmp, "S3", patch)


def test_missing_path_fails_closed(tmp):
    approve(tmp)
    assert "cannot find the target" in hook(tmp, "S3", "unknown")


def test_version_shim_checks_each_target_from_outside(tmp):
    (tmp / "proj/.ultra_flow/config.toml").write_text('uf_version = ">=99,<100"\n')
    target = tmp / "proj/src/allowed.txt"
    patch = f"*** Begin Patch\n*** Add File: notes.txt\n+hello\n*** Add File: {target}\n+hello\n*** End Patch"
    assert 'uv tool install "ultra-flow>=99,<100"' in hook(tmp, "S5", patch)
