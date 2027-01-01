import json
import subprocess

import pytest

from ultra_flow import modules

TOML = 'id = "{id}"\ndescription = "d"\nevents = ["pre_tool"]\ncommand = ["false"]\n'


def module(root, mid, text=TOML):
    (root / mid).mkdir(parents=True)
    (root / mid / "module.toml").write_text(text.format(id=mid))
    return root / mid / "module.toml"


def test_project_module_shadowing_a_builtin_fails_with_both_paths(tmp_path, monkeypatch):
    builtin = tmp_path / "pkg"
    first = module(builtin, "scope")
    monkeypatch.setattr(modules, "builtin_dir", lambda: builtin)
    second = module(tmp_path / ".ultra_flow/modules", "scope")
    with pytest.raises(modules.ModuleError) as err:
        modules.discover(tmp_path / ".ultra_flow")
    assert str(first) in str(err.value) and str(second) in str(err.value)


def test_manifest_validation_names_the_key(tmp_path):
    bad = module(tmp_path, "x", 'id = "x"\ndescription = "d"\nevents = ["whenever"]\ncommand = ["true"]\n')
    with pytest.raises(modules.ModuleError, match="events"):
        modules.load(bad)


def test_warn_records_and_does_not_block(tmp_path):
    m = modules.load(module(tmp_path, "x"))
    report = tmp_path / "runs/report-c.jsonl"
    assert modules.evaluate(m, "warn", lambda: {"verdict": "fail", "reason": "r"}, report) is None
    assert json.loads(report.read_text())["reason"] == "r"
    assert modules.evaluate(m, "block", lambda: {"verdict": "fail", "reason": "r"}, report)["reason"] == "r"


def test_off_never_runs_the_module(tmp_path):
    m = modules.load(module(tmp_path, "x"))

    def must_not_run():
        pytest.fail("a module in mode off must not be spawned")

    assert modules.evaluate(m, "off", must_not_run, None) is None


def test_uf_modules_json_is_valid(tmp_path):
    out = subprocess.run(["uf", "-C", str(tmp_path), "modules", "--json"], capture_output=True, text=True, check=True).stdout
    assert isinstance(json.loads(out), list)


def test_pack_python_runs_on_ufs_interpreter():
    import sys

    from ultra_flow.modules.protocol import python_argv

    assert python_argv(["python", "scan.py"]) == [sys.executable, "scan.py"]
    assert python_argv(["python3", "-c", "x"])[0] == sys.executable
    assert python_argv(["node", "x.js"]) == ["node", "x.js"]
