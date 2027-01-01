import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ultra_flow import junit, modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import load_rules

PACK = Path(__file__).resolve().parents[1] / "packs/uf-terraform"


@pytest.mark.parametrize("marker", ["main.tf", "main.tofu", ".terraform.lock.hcl"])
def test_detect_terraform_pack(tmp_path, capsys, marker):
    root = shutil.copytree(PACK / "fixtures/passing", tmp_path / "project")
    if marker != "main.tf":
        (root / "main.tf").unlink()
        (root / marker).touch()
    state = root / ".ultra_flow"
    state.mkdir()
    assert main(["-C", str(root), "pack", "add", str(PACK)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == ".: uf-terraform"
    assert {rule["id"] for rule in load_rules(state)} == {"mock_provider", "override_resource", "timestamp", "uuid"}


def test_doctor_checks_both_fixtures(tmp_path, capsys):
    if not shutil.which("terraform"):
        pytest.skip("Install Terraform to exercise JUnit reports")
    pack = shutil.copytree(PACK, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("junit.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing/main.tf", fixtures / "failing/main.tf")
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


def test_opentofu_reports(tmp_path):
    if not shutil.which("tofu"):
        pytest.skip("Install OpenTofu to exercise its JSON reports")
    module = modules.load(PACK / "modules/terraform-validate/module.toml")
    module.params["runtime"] = "tofu"
    for fixture, code in (("passing", 0), ("failing", 1)):
        root = shutil.copytree(PACK / "fixtures" / fixture, tmp_path / fixture)
        (root / "main.tf").rename(root / "main.tofu")
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", ["main.tofu"])
        assert protocol.call(module, request, root, strict=True)["verdict"] == "pass"
        result = subprocess.run([sys.executable, PACK / "modules/tofu_junit.py"], cwd=root, check=False)
        assert result.returncode == code
        report = junit.parse(root / "junit.xml")
        assert report.executed == 1 and report.failed == code
        assert report.tests[0].id == "main.tftest.hcl::redundancy"


BUCKET = 'resource "aws_s3_bucket" "logs" {\n  bucket = "example-test-logs"\n  acl = "public-read"\n}\n'


@pytest.mark.parametrize("name,defect,diagnostic", [
    ("terraform-validate", 'output "bad" { value = var.missing }', "undeclared input variable"),
    ("tflint", 'variable "unused" {}', "terraform_unused_declarations"),
    ("trivy", BUCKET, "AWS-0086"),
    ("checkov", BUCKET, "CKV_AWS_"),
])
def test_task_end_validator(tmp_path, monkeypatch, name, defect, diagnostic):
    assert name in stacks.load(PACK)["validators"]
    module = modules.load(PACK / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    tool = module.command[2]
    if not shutil.which(tool):
        pytest.skip(f"Install {tool} to exercise its real diagnostics")
    monkeypatch.setenv("TRIVY_SKIP_CHECK_UPDATE", "true")
    for fixture, want in (("passing", "pass"), ("failing", "fail")):
        root = shutil.copytree(PACK / "fixtures" / fixture, tmp_path / fixture)
        if want == "fail":
            (root / "defect.tf").write_text(defect + "\n", encoding="utf-8")
        request = protocol.request(module, {"kind": "task_end"}, root, None, None, "block", ["main.tf"])
        result = protocol.call(module, request, root, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert diagnostic in result["reason"]
