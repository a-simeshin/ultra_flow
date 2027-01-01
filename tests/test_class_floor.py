import json
import shutil

import test_lint
from test_lint import FIXTURES, STATE, uf

from ultra_flow import state
from ultra_flow.gates import size
from ultra_flow.modules import builtins

repo = test_lint.repo


def contract(repo, cls, files):
    c = state.read_json(FIXTURES / "contract.json")
    c.update(source="manual", plan_hash=None, scenarios=[], tasks=[{**c["tasks"][0], "files": files}])
    c["class"] = cls
    state.write_json(repo / STATE / "contract.json", c)
    shutil.rmtree(repo / "openspec", ignore_errors=True)
    return c


def test_a_migration_yields_floor_l(tmp_path):
    cls, why = size.classify(tmp_path, ["src/app.py", "db/migration/V2__add.sql"])
    assert cls == "L"
    assert "migration: db/migration/V2__add.sql" in why


def test_a_classes_toml_path_floor_applies(tmp_path):
    (tmp_path / ".ultra_flow").mkdir()
    (tmp_path / ".ultra_flow/classes.toml").write_text('[[floor]]\nclass = "M"\npaths = ["billing/**"]\n')
    assert size.classify(tmp_path, ["src/app.py"])[0] == "XS"
    cls, why = size.classify(tmp_path, ["billing/rates.py"])
    assert cls == "M"
    assert why[-1] == ".ultra_flow/classes.toml floor M: paths billing/rates.py"


def test_min_files_trigger_and_profile_triggers(tmp_path):
    state_dir = tmp_path / ".ultra_flow"
    (state_dir / "profiles/data").mkdir(parents=True)
    (state_dir / "config.toml").write_text('profile = "data"\n')
    (state_dir / "profiles/data/profile.toml").write_text('product = "software"\ntriggers = ["marts/*.sql"]\n')
    (state_dir / "classes.toml").write_text('[[floor]]\nclass = "S"\nmin_files = 2\n[[floor]]\nclass = "M"\ntrigger = "contract"\n')
    assert size.classify(tmp_path, ["a.py", "b.py"])[0] == "S"
    assert size.classify(tmp_path, ["api/openapi.yaml"])[0] == "M"
    cls, why = size.classify(tmp_path, ["marts/orders.sql"])
    assert (cls, why[-1]) == ("L", "trigger: marts/orders.sql (profile data)")


def test_declared_below_the_floor_fails_lint(repo):
    (repo / ".ultra_flow/classes.toml").write_text('[[floor]]\nclass = "M"\npaths = ["src/**"]\n')
    contract(repo, "S", ["src/export.py"])
    result = uf(repo, "lint", "demo")
    assert result.returncode == 1
    assert "class S is below the floor M: 1 files; modules: .; .ultra_flow/classes.toml floor M: paths src/export.py" in result.stderr
    contract(repo, "L", ["src/export.py"])  # raising the class is allowed
    assert "below the floor" not in uf(repo, "lint", "demo").stderr


def test_uf_class(repo):
    (repo / ".ultra_flow/classes.toml").write_text('[[floor]]\nclass = "M"\npaths = ["src/**"]\n')
    contract(repo, "S", ["src/export.py"])
    assert json.loads(uf(repo, "class", "demo", "--json").stdout)["class"] == "M"


def test_agent_write_to_classes_toml_is_denied():
    verdict = builtins.protected_state({"paths": [".ultra_flow/classes.toml"], "changes": []})
    assert verdict["verdict"] == "fail"


def test_openspec_proposal_declares_the_class(repo):
    (repo / "openspec/changes/demo/proposal.md").write_text("## Why\n\nClass: XS (tiny, see team.md)\n")
    (repo / ".ultra_flow/classes.toml").write_text('[[floor]]\nclass = "M"\npaths = ["*"]\n')
    test_lint.convert(repo)
    assert state.read_json(repo / STATE / "contract.json")["class"] == "XS"
    assert "class XS is below the floor M" in uf(repo, "lint", "demo").stderr
