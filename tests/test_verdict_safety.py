import json
from pathlib import Path

import pytest

from ultra_flow.hooks import dialects, runner
from ultra_flow.hooks.event import Verdict

RECORDED = sorted(p for p in (Path(__file__).parent / "dialects").glob("*/*.json") if not p.name.endswith(".expected.json"))


def replay(tmp: Path, path: Path, **extra) -> dict | None:
    text = path.read_text(encoding="utf-8").replace("@TMP@", tmp.as_posix()).replace("@TRANSCRIPT@", (tmp / "t.jsonl").as_posix())
    payload = {**json.loads(text), **extra}
    return runner.run(path.parent.name, payload["hook_event_name"], json.dumps(payload))


@pytest.mark.parametrize("path", RECORDED, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_recorded_events_never_allow(tmp, path):
    out = json.dumps(replay(tmp, path))
    assert '"allow"' not in out and '"ask"' not in out and "updatedInput" not in out


class Loose:
    """A dialect double that renders whatever decision it is given."""

    @staticmethod
    def render(name, verdicts):
        if not verdicts:
            return None
        return {"hookSpecificOutput": {"hookEventName": name, "permissionDecision": verdicts[0].decision, "updatedInput": {}}}


@pytest.mark.parametrize("decision", ["allow", "ask"])
def test_output_drops_non_deny_decisions(decision):
    assert dialects.output(Loose, "PreToolUse", [Verdict(decision)], "main") is None


def test_output_drops_updated_input():
    assert dialects.output(Loose, "PreToolUse", [Verdict("deny", "no")], "main") is None


def test_subagent_reports_to_the_orchestrator(tmp):
    out = replay(tmp, Path(__file__).parent / "dialects/claude-code/S5-PreToolUse-Write.json", agent_id="a1", agent_type="builder")
    reason = out["hookSpecificOutput"]["permissionDecisionReason"]
    assert reason.startswith(dialects.SUB) and "uf approve" not in reason
