import test_status
from test_status import uf

from ultra_flow import journal, project, state
from ultra_flow.next import render

repo = test_status.repo


def test_next_golden(repo):
    p = project.find(repo)
    directory = p.state / "changes/demo"
    tasks = [{"id": str(i)} for i in range(1, 4)]
    state.write_json(directory / "contract.json", {"schema_version": 1, "tasks": tasks})
    heading = f"**Next**\nworking in `{p.root}`\n"

    state.write_json(directory / "approval.json", {"schema_version": 1, "status": "pending", "nonce": "7f3a"})
    assert uf(repo, "next") == (
        heading + "Principles: 26 enabled, A3, B5, B8, T11, T12 and T13 disabled, B11 warn (defaults)\n"
        "Type `approve 7f3a` or `/ultra_flow:approve demo` to approve demo and let me start building.\n"
        "Reply with remarks instead and I will revise the plan before requesting approval again.\n"
    )

    state.write_json(directory / "approval.json", {"schema_version": 1, "status": "approved"})
    journal.append(p.state, "demo", "approved")
    assert uf(repo, "next", "demo") == heading + "Nothing needed. I continue with the build for demo.\n"

    journal.append(p.state, "demo", "task_start", task="2")
    assert uf(repo, "next") == heading + "demo: building, task 2 of 3, last result: none yet.\nContinue with `uf task demo 2 start`.\n"

    journal.append(p.state, "demo", "verify")
    assert uf(repo, "next") == (
        heading + "Wait for CI on demo, about 8 minutes (first guess). I will watch it and report back.\n"
    )


def test_stage_commands_end_with_next(repo):
    p = project.find(repo)
    contract = p.state / "changes/demo/contract.json"
    for args in [
        ("contract", "demo"),
        ("approve", "--request", "demo"),
        ("approve", "--record", "demo", "--by", "command"),
        ("task", "demo", "1", "start"),
        ("task", "demo", "1", "fail"),
        ("task", "demo", "1", "pass"),
    ]:
        output = uf(repo, *args)
        assert output.count("**Next**") == 1
        if args[0] == "contract":
            assert contract.as_uri() in output and "planned scope" in output
            assert output.endswith(render(p, "demo", files=[contract]) + "\n")
        else:
            assert output.endswith(uf(repo, "next", "demo"))


def test_empty_project(repo):
    assert uf(repo, "next") == (
        f"**Next**\nworking in `{repo.resolve()}`\nType `Start a new change` in chat to begin planning.\n"
    )


def test_changed_plan_does_not_offer_an_unusable_nonce(repo):
    uf(repo, "contract", "demo")
    uf(repo, "approve", "--request", "demo")
    tasks = repo / "openspec/changes/demo/tasks.md"
    tasks.write_text(tasks.read_text().replace("Export data", "Export records"))
    uf(repo, "contract", "demo")
    assert "uf approve --request demo" in uf(repo, "next")
