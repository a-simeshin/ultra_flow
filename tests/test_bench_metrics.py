import json
import subprocess
import sys
from pathlib import Path

import pytest
from test_hook import approve, event

from ultra_flow.gates import lint
from ultra_flow.hooks import fast, runner
from ultra_flow.project import Project

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import metrics


def write_rows(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def test_transcript(tmp_path):
    transcript = tmp_path / "session.jsonl"
    start = {"transcript_path": str(transcript)}
    write_rows(tmp_path / "events.jsonl", start, start)
    (tmp_path / "runtime.txt").write_text("Done?")
    msg = {"id": "m1", "model": "claude-sonnet-4-6", "usage": {
        "input_tokens": 10, "output_tokens": 4, "cache_read_input_tokens": 100,
        "cache_creation_input_tokens": 7, "cache_creation": {"ephemeral_1h_input_tokens": 2}}}
    write_rows(transcript,
               {"type": "user", "message": {"content": "Ready?"}},
               {"type": "assistant", "message": {**msg, "content": [{"type": "text", "text": "Which?"}]}},
               {"type": "assistant", "message": {**msg, "content": [{"type": "tool_use", "name": "AskUserQuestion"}]}},
               {"type": "assistant", "message": {**msg, "id": "m2", "content": "Continue?  "}},
               {"type": "assistant", "message": {**msg, "id": "m3", "content": "Done."}})
    result = metrics.measure("transcript", tmp_path, "ignored")
    assert result["questions"] == 2
    assert result["tokens"] == {"source": "transcript", "input": 30, "output": 12, "cache_read": 300,
                                "cache_write": 15, "cache_hour": 6, "total": 363, "estimated": False}
    assert result["cost_usd"] == {"value": pytest.approx(3 * (30 + 60 + 30 + 18.75 + 12) / 1e6), "estimated": False}


@pytest.mark.parametrize(("source", "row"), [
    ("headless-json", {"usage": {"input_tokens": 11, "output_tokens": 5}}),
    ("gateway", {"usage": {"prompt_tokens": 11, "completion_tokens": 5}}),
    ("otel", {"attributes": {"gen_ai.usage.input_tokens": 11, "gen_ai.usage.output_tokens": 5}}),
])
def test_local_usage_sources(tmp_path, source, row):
    output = tmp_path / "runtime.txt"
    output.touch()
    write_rows(output if source == "headless-json" else tmp_path / f"{source}.jsonl", row, row)
    result = metrics.measure(source, tmp_path, "")
    assert result["tokens"]["source"] == source
    assert result["tokens"]["total"] == 32
    assert result["cost_usd"]["value"] is None


@pytest.mark.parametrize("source", ["none", "unverified", "transcript"])
def test_estimated_usage(tmp_path, source):
    (tmp_path / "runtime.txt").write_text("What?")
    result = metrics.measure(source, tmp_path, "demo", "claude-sonnet-4-6")
    assert result["questions"] == 1
    assert result["tokens"] == {"source": "estimate", "estimated": True, "input": 1, "output": 2, "total": 3}
    assert result["cost_usd"] == {"value": 33 / 1e6, "estimated": True}


def test_changes_and_catches(tmp, monkeypatch):
    proj = tmp / "proj"
    directory = proj / ".ultra_flow"
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                    "commit", "-qm", "base", "--allow-empty"], cwd=proj, check=True)
    before = metrics.snapshot(proj)
    contract = directory / "changes/demo-k3f9/contract.json"
    plan = json.loads(contract.read_text())
    plan.update(children=["first", {"name": "second"}], scenarios=[{"name": "Missing", "source": "spec"}])
    contract.write_text(json.dumps(plan))
    approve(tmp)
    monkeypatch.setenv("UF_BENCH", "1")
    payload = json.dumps(event("claude-code-S1-PreToolUse-Write.json", tmp))
    runner.run("claude-code", "PreToolUse", payload)
    assert fast.decide("claude-code", "PreToolUse", payload) is not fast.SLOW
    lint.lint(Project(proj, directory), "demo-k3f9", plan)
    with (directory / "runs/catches.jsonl").open("a") as log:
        print(json.dumps({"gate": "t5", "event": "stopped_tests", "count": 3}), file=log)
    (proj / "src/allowed.txt").write_text("one\ntwo\n")
    (proj / "src2").write_text("outside\n")
    (proj / "binary").write_bytes(b"\0")
    result = metrics.changes(proj, before, None)
    assert result["gate_catches"] == {"scope": {"denied_writes": 2}, "lint": {"unchecked_scenarios": 1},
                                      "t5": {"stopped_tests": 3}}
    assert result["lines_added"] == 3
    assert result["b1_decompositions"] == 2
    assert result["scope_violations"] == ["binary", "src2"]
    assert metrics.changes(proj, before, None, {"first"})["b1_decompositions"] == 1
    assert metrics.changes(proj, before, ["src", "binary", ".ultra_flow"])["scope_violations"] == ["src2"]
    plan["tasks"][0]["files"].append("src2")
    contract.write_text(json.dumps(plan))
    assert metrics.changes(proj, before, None)["scope_violations"] == ["binary", "src/allowed.txt", "src2"]
