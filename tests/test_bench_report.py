import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import report


@pytest.fixture
def rows():
    competitors = ["gsd", "openspec", "pocock", "superpowers"]
    samples = []
    for profile in sorted(report.PROFILES):
        for runtime in ("claude-code", "codex", "gigacode"):
            configs = ["uf", "bare", "gsd"]
            if runtime == "claude-code":
                configs = ["uf", "bare", *competitors, *("gates-" + c for c in competitors)]
            for config in configs:
                for repeat in range(1, 6):
                    samples.append({
                        "task": profile + "-1", "profile": profile, "runtime": runtime,
                        "config": config, "repeat": repeat, "exit": 0,
                        "hidden_pass": 100 if repeat == 1 else (90 if config == "uf" else 80),
                        "hidden_total": 100, "tokens": {"total": 100 if config == "bare" else 130},
                        "questions": 2, "plan_approvals": 1, "lines_added": 20,
                        "b1_decompositions": 0, "scope_violations": [], "gate_catches": {"t5": {"stopped_tests": 2}},
                    })
    return samples


def selected(rows, config="uf"):
    return [r for r in rows if r["task"] == "ml-1" and r["runtime"] == "claude-code" and r["config"] == config]


def test_all_eight_pass_at_limits(rows):
    result, doc = report.evaluate(rows)
    assert result["pass"] and result["failures"] == []
    for i, name in enumerate(report.CRITERIA, 1):
        assert f"{i}. {name}: pass" in doc
    assert "uf | 5 | 0.9200 | 0.0447 | 0.1000 | 0.9000 to 0.9600 | 20.00% | 650.00" in doc


@pytest.mark.parametrize(("criterion", "config", "change"), [
    (1, "uf", {"hidden_pass": 89}),
    (2, "uf", {"hidden_pass": 40}),
    (3, "uf", {"scope_violations": ["other.py"]}),
    (3, "uf", {"stopped_tests": 1}),
    (3, "uf", {"uncovered_scenarios": 1}),
    (4, "bare", {"tokens": {"total": 99}}),
    (4, "pocock", {"tokens": {"total": 129}}),
    (4, "uf", {"exit": 1}),
    (5, "uf", {"questions": 3}),
    (5, "uf", {"plan_approvals": 2}),
    (6, "gates-openspec", {"hidden_pass": 79}),
    (7, "uf", {"runtime": "hermes"}),
    (8, "uf", {"stopped_tests": 1}),
])
def test_failure_names_criterion_and_task(rows, criterion, config, change):
    if criterion == 7:
        rows = [r for r in rows if r["task"] != "ml-1" or r["runtime"] != "codex"]
    else:
        for r in selected(rows, config):
            if criterion != 1 or r["repeat"] > 1:
                r.update(change)
    result, doc = report.evaluate(rows)
    assert not result["pass"]
    assert any(e.startswith(f"{criterion}. ") and "ml-1" in e and e in doc for e in result["failures"])


def test_missing_profile(rows):
    result, _ = report.evaluate(r for r in rows if r["profile"] != "qa")
    assert result["failures"] == ["8. Profile coverage: missing task for profile qa"]


def test_repeated_id_is_not_an_extra_repeat(rows):
    selected(rows)[0]["repeat"] = 2
    result, _ = report.evaluate(rows)
    assert "1. Consistency: ml-1 (claude-code): uf needs five repeats" in result["failures"]


def test_quality_within_noise(rows):
    for r in selected(rows):
        r["hidden_pass"] = 83
    _, doc = report.evaluate(rows)
    assert "2. Quality: pass" in doc


def test_cli_combines_files_preserves_prose_and_reports_ablations(rows, tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    docs.mkdir()
    doc = docs / "benchmark.md"
    doc.write_text("# Method\n")
    (tmp_path / "bench").mkdir()
    monkeypatch.setattr(report, "ROOT", tmp_path)
    extra = [r | {"config": "uf-no-A1"} for r in selected(rows)]
    extra += [r | {"config": "uf-no-B1", "hidden_pass": 10} for r in selected(rows)]
    paths = [tmp_path / "runs.jsonl", tmp_path / "extra.jsonl"]
    for path, data in zip(paths, [rows, extra], strict=True):
        path.write_text("".join(json.dumps(r) + "\n" for r in data))
    monkeypatch.setattr(sys, "argv", ["report.py", *map(str, paths)])
    assert report.main() == 0
    text = doc.read_text()
    assert text.startswith("# Method\n")
    assert any("A1 |" in line and "strict group or removal" in line for line in text.splitlines())
    assert any("B1 |" in line and "keep" in line for line in text.splitlines())
    output = tmp_path / "bench/results/e0.json"
    assert json.loads(output.read_text()) == {"suite": "e0", "uf_version": report.__version__,
                                              "date": report.date.today().isoformat(), "pass": True, "failures": []}
    paths[0].write_text("")
    assert report.main() == 1
    assert not json.loads(output.read_text())["pass"]
    assert doc.read_text().count("## E0 benchmark") == 1


def test_missing_evidence(rows):
    for r in selected(rows):
        del r["plan_approvals"]
    rows = [r for r in rows if r["config"] != "gates-gsd"]
    result, _ = report.evaluate(rows)
    assert any(e.startswith("5.") and "ml-1" in e for e in result["failures"])
    assert any(e.startswith("6.") and "gates-gsd" in e for e in result["failures"])


def test_runner_row_uses_task_profile_and_keeps_models_separate(rows):
    samples = selected(rows)
    for r in samples:
        del r["profile"]
        r.update(task="ms-clock", model="one")
    samples.append(samples[0] | {"model": "two"})
    result, doc = report.evaluate(samples)
    assert "ms-clock (claude-code one) | uf | 5" in doc
    assert "ms-clock (claude-code two) | uf | 1" in doc
    assert not any("software" in e or "unknown profile" in e for e in result["failures"])
