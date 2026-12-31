import json
import subprocess
from pathlib import Path

import pytest

from ultra_flow import modules
from ultra_flow.modules import builtins, protocol

FIX = Path(__file__).parent / "fixtures/modules"
CONTRACT = {"tasks": [{"id": "1", "title": "t", "files": ["src/allowed.txt"], "tests": [], "depends": []}]}


def manifest(tmp_path, command, fail="closed", timeout=10):
    (tmp_path / "m").mkdir(exist_ok=True)
    path = tmp_path / "m/module.toml"
    path.write_text(f'id = "m"\ndescription = "d"\nevents = ["pre_tool"]\ncommand = {json.dumps(command)}\nfail = "{fail}"\n[params]\ntimeout = {timeout}\n')
    return modules.load(path)


def req(m, paths=()):
    return protocol.request(m, {"kind": "pre_tool"}, Path("."), "demo", CONTRACT, "block", list(paths))


SLEEP = ["python3", "-c", "import time; time.sleep(5)"]


def test_timeout_fails_closed(tmp_path):
    m = manifest(tmp_path, SLEEP, "closed", 0.5)
    out = protocol.run(m, req(m), tmp_path)
    assert out["verdict"] == "fail" and "timed out" in out["reason"]


def test_timeout_fails_open_with_a_report_line(tmp_path):
    m = manifest(tmp_path, SLEEP, "open", 0.5)
    report = tmp_path / "runs/report.jsonl"
    assert protocol.run(m, req(m), tmp_path, report)["verdict"] == "pass"
    assert "timed out" in json.loads(report.read_text())["failed_open"]


@pytest.mark.parametrize("command", [["python3", "-c", "print('{not json')"], ["python3", "-c", "print('[]')"], ["no-such-binary-uf"]])
def test_bad_output_or_missing_binary_never_raises(tmp_path, command):
    m = manifest(tmp_path, command)
    assert protocol.run(m, req(m), tmp_path)["verdict"] == "fail"


def test_shell_free_failing_fixture_module(tmp_path):
    m = modules.load(FIX / "broken/module.toml")
    out = protocol.run(m, req(m), tmp_path)
    assert out["verdict"] == "fail" and "exit 3" in out["reason"]


def test_uv_script_module_round_trip(tmp_path):
    m = modules.load(FIX / "echo/module.toml")
    out = protocol.run(m, req(m), tmp_path)
    assert out == {"verdict": "pass", "reason": "echo echo", "findings": [], "context": "block"}


@pytest.mark.parametrize("paths", [["src/allowed.txt"], ["src/forbidden.txt"]])
def test_builtin_gives_the_same_verdict_in_process_and_over_the_protocol(tmp_path, paths):
    m = modules.discover()["scope"]
    payload = req(m, paths)
    direct = {"reason": "", "findings": [], "context": "", **builtins.scope(payload)}
    assert protocol.run(m, payload, tmp_path) == direct
    assert direct["verdict"] == ("pass" if paths == ["src/allowed.txt"] else "fail")


def test_uf_module_run_unknown_id_fails_as_a_verdict():
    out = subprocess.run(["uf", "module", "run", "nope"], input="{}", capture_output=True, text=True, check=True).stdout
    assert json.loads(out)["verdict"] == "fail"
