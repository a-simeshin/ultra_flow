import json
import re
import shutil
import subprocess
from pathlib import Path

from ultra_flow.contract import model

FIXTURE = Path(__file__).parent / "fixtures/projects/minimal"
CONTRACT = ".ultra_flow/changes/demo-k3f9/contract.json"


def uf(*args, cwd):
    return subprocess.run(["uf", *args], cwd=cwd, capture_output=True, text=True, check=False)


def test_fixture_contract_is_valid():
    assert model.validate(json.loads((FIXTURE / CONTRACT).read_text())) == []


def test_contract_without_task_files_fails(tmp_path):
    proj = shutil.copytree(FIXTURE, tmp_path / "proj")
    c = json.loads((proj / CONTRACT).read_text())
    del c["tasks"][0]["files"]
    assert any("tasks[0].files" in p for p in model.validate(c))
    (proj / CONTRACT).write_text(json.dumps(c))
    r = uf("contract", "check", "demo-k3f9", cwd=proj)
    assert r.returncode == 1 and "tasks[0].files" in r.stdout
    assert uf("contract", "check", "demo-k3f9", cwd=FIXTURE).returncode == 0


def test_unknown_dependency_and_mode_fail():
    c = json.loads((FIXTURE / CONTRACT).read_text())
    c["mode"] = "yolo"
    c["tasks"][0]["depends"] = ["9"]
    problems = model.validate(c)
    assert any(p.startswith("mode") for p in problems) and any("unknown task '9'" in p for p in problems)


def test_contract_show_json():
    r = uf("contract", "show", "demo-k3f9", "--json", cwd=FIXTURE)
    assert json.loads(r.stdout)["name"] == "demo-k3f9"


def test_change_name_is_unique_slug_with_base32_suffix(tmp_path):
    r = uf("change", "name", "add-export", cwd=tmp_path)
    assert re.fullmatch(r"add-export-[a-z2-7]{4}", r.stdout.strip())
