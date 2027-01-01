import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import latency


def samples(ms_write, ms_read, n=100):
    return [("write", ms_write), ("read", ms_read)] * n


def test_within_budget_passes():
    report = latency.summarize({"claude-code": samples(40, 30)}, budget=100)
    assert report["pass"] and report["suite"] == "latency" and report["failures"] == []
    assert report["runtimes"]["claude-code"]["write"] == {"n": 100, "p50_ms": 40, "p95_ms": 40, "max_ms": 40}


def test_p95_over_budget_fails():
    timings = [("write", 40.0)] * 90 + [("write", 250.0)] * 10 + [("read", 30.0)] * 100
    report = latency.summarize({"gigacode": timings}, budget=100)
    assert report["pass"] is False
    assert report["failures"] == ["gigacode write: p95 250.0 ms over the 100 ms budget"]


def test_a_slow_read_fails_too():
    assert latency.summarize({"gigacode": samples(40, 180)}, budget=100)["pass"] is False


def test_report_carries_the_release_suite_fields():
    from ultra_flow import __version__

    report = latency.summarize({"claude-code": samples(1, 1)})
    assert {"suite", "uf_version", "pass", "failures"} <= set(report) and report["uf_version"] == __version__
