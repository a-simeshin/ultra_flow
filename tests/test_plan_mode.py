import json
import subprocess
from pathlib import Path

EVENT = Path(__file__).parent / "dialects/claude-code/plan-PreToolUse-ExitPlanMode.json"


def run(payload):
    r = subprocess.run(["uf", "hook", "claude-code", "PreToolUse"], input=json.dumps(payload), capture_output=True, text=True, check=True)
    return json.loads(r.stdout) if r.stdout.strip() else None


def event(tmp):
    return json.loads(EVENT.read_text().replace("@TMP@", json.dumps(str(tmp))[1:-1]))


def test_exit_plan_mode_adds_context_and_decides_nothing(tmp):
    out = run(event(tmp))["hookSpecificOutput"]
    assert "approving this plan does not approve the work" in out["additionalContext"]
    assert "permissionDecision" not in out and "allow" not in json.dumps(out), "uf never allows, the human still decides"
    assert not list((tmp / "proj/.ultra_flow").rglob("approval.json")), "the hook writes no approval"


def test_exit_plan_mode_outside_a_project_is_silent(tmp):
    e = event(tmp)
    e["cwd"] = str(tmp / "home")
    assert run(e) is None
