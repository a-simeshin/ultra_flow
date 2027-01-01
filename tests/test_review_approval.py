import json
import subprocess

from test_hook import approve, event, reason, run

from ultra_flow import approval, project
from ultra_flow.gates import review

NAME = "demo-k3f9"


def write(tmp):
    e = event("claude-code-S1-PreToolUse-Write.json", tmp)
    e["tool_input"]["file_path"] = str(tmp / "proj/src/allowed.txt")
    return run("claude-code", "PreToolUse", e)


def recorded(tmp, verdict="PASS"):
    review.record(project.find(tmp / "proj"), NAME, "opus", verdict, "1. A finding." if verdict == "FAIL" else "")


def as_class(tmp, cls):
    path = tmp / f"proj/.ultra_flow/changes/{NAME}/contract.json"
    path.write_text(path.read_text().replace('"class": "XS"', f'"class": "{cls}"'))


def request(tmp):
    return subprocess.run(["uf", "-C", str(tmp / "proj"), "approve", "--request", NAME], capture_output=True, text=True, check=False)


def test_editing_review_after_approval_denies_writes(tmp):
    recorded(tmp)
    approve(tmp)
    assert write(tmp) is None
    path = tmp / f"proj/.ultra_flow/changes/{NAME}/review.md"
    path.write_text(path.read_text().replace("Verdict: PASS", "Verdict: PASS\n\nAdded later."))
    assert "review.md changed after approval" in reason(write(tmp))


def test_line_endings_do_not_void_the_approval(tmp):
    recorded(tmp)
    approve(tmp)
    path = tmp / f"proj/.ultra_flow/changes/{NAME}/review.md"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert write(tmp) is None


def test_class_s_needs_a_pass_review(tmp):
    as_class(tmp, "S")
    r = request(tmp)
    assert r.returncode == 1 and "needs a PASS plan review" in r.stderr
    recorded(tmp)
    assert request(tmp).returncode == 0
    assert approval.read(tmp / "proj/.ultra_flow", NAME)["review"] == "PASS"


def test_xs_skips_review(tmp):
    assert request(tmp).returncode == 0
    assert approval.read(tmp / "proj/.ultra_flow", NAME)["review"] == "skipped (XS)"


def test_unresolved_review_goes_to_the_human(tmp):
    as_class(tmp, "S")
    recorded(tmp, "FAIL")
    recorded(tmp, "FAIL")  # cycle 2 ends with FAIL
    assert request(tmp).returncode == 0
    data = approval.read(tmp / "proj/.ultra_flow", NAME)
    assert data["review"] == "unresolved" and data["review_findings"][0]["findings"] == "1. A finding."
    out = subprocess.run(["uf", "-C", str(tmp / "proj"), "next", "--json"], capture_output=True, text=True, check=True).stdout
    assert "Unresolved review findings from opus (cycle 2):\n1. A finding." in json.loads(out)["next"]
