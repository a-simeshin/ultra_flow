import os
import subprocess
import tomllib

import pytest
from test_hook import event, run
from test_init_propose import project, propose

from ultra_flow import state
from ultra_flow.principles import config as selection


def uf_init(root, flag, **env):
    base = {k: v for k, v in os.environ.items() if k != "CI"}
    return subprocess.run(["uf", "init", flag, "-C", str(root)], capture_output=True, text=True, check=False,
                          stdin=subprocess.PIPE, env=base | env)


def approve(root, tmp_path, runtime="claude-code"):
    request = state.read_json(root / ".ultra_flow/runs/setup-pending.json")
    payload = event(f"{runtime}-S1-UserPromptSubmit-prompt.json", tmp_path) | {"cwd": str(root)}
    run(runtime, "UserPromptSubmit", payload | {"prompt": f"approve setup {request['nonce']}"})


def test_apply_without_approval_refuses(tmp_path):
    root = project(tmp_path)
    propose(root)
    r = uf_init(root, "--apply")
    assert r.returncode == 1 and "not approved" in r.stderr and "approve setup" in r.stderr
    assert not (root / ".ultra_flow/principles.toml").exists()


@pytest.mark.parametrize("runtime", ["claude-code", "gigacode"])
def test_apply_after_phrase_writes_settings(tmp_path, runtime):
    root = project(tmp_path)
    proposal, _ = propose(root)
    if runtime == "gigacode":  # GigaCode's second, empty UserPromptSubmit must not approve
        payload = event("gigacode-S1-UserPromptSubmit-empty.json", tmp_path) | {"cwd": str(root)}
        run("gigacode", "UserPromptSubmit", payload)
        assert state.read_json(root / ".ultra_flow/runs/setup-pending.json")["status"] == "pending"
    approve(root, tmp_path, runtime)
    r = uf_init(root, "--apply")
    assert r.returncode == 0, r.stderr
    written = selection.read(root / ".ultra_flow")
    assert set(written["principles"]) == set(proposal["principles"])
    for entry in written["principles"].values():
        assert entry["selected_by"] and entry["selected_at"].endswith("+00:00")
    cfg = tomllib.loads((root / ".ultra_flow/config.toml").read_text())
    assert cfg["language"] == {"artifacts": "en"} and cfg["uf_version"].startswith(">=0.1,<1")
    assert cfg["paths"][0]["check"] == {"fast": "make test", "full": "make check"} and "results" not in cfg["paths"][0]
    assert not (root / ".ultra_flow/setup.proposed.toml").exists()


def test_edited_after_approval_refuses(tmp_path):
    root = project(tmp_path)
    propose(root)
    approve(root, tmp_path)
    with (root / ".ultra_flow/setup.proposed.toml").open("a") as f:
        f.write("\n[principles.B2]\nenabled = false\n")
    r = uf_init(root, "--apply")
    assert r.returncode == 1 and "changed after approval" in r.stderr
    assert not (root / ".ultra_flow/principles.toml").exists()


def test_approve_setup_command(tmp_path):
    root = project(tmp_path)
    propose(root)
    payload = event("claude-code-S7-UserPromptExpansion-approve.json", tmp_path) | {"cwd": str(root)}
    run("claude-code", "UserPromptExpansion", payload | {"command_name": "ultra_flow:approve", "command_args": "setup"})
    assert uf_init(root, "--apply").returncode == 0


def test_defaults_need_ci_or_tty(tmp_path):
    root = project(tmp_path)
    r = uf_init(root, "--defaults")
    assert r.returncode == 1 and "only in CI or at a terminal" in r.stderr
    assert not (root / ".ultra_flow/principles.toml").exists()
    assert uf_init(root, "--defaults", CI="true").returncode == 0
    written = selection.read(root / ".ultra_flow")["principles"]
    assert written and {e["selected_by"] for e in written.values()} == {"defaults"}
