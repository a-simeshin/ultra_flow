import pytest

from ultra_flow import cli, render

ITEMS = [
    "The test reproduces a bug or contract violation beyond the happy path.",
    "The test checks contract guarantees and vulnerable points.",
    "Production code contains no test-only code.",
    "Each database test has a valid justification for using a real database.",
]


@pytest.mark.parametrize(("stage", "subject"), [("plan-reviewer", "plan"), ("verification", "task")])
def test_review_prompt(stage, subject):
    prompt = render.render_all()["claude-code"][f"agents/{stage}.md"]
    assert "uf slot show t14" in prompt
    for item in ITEMS:
        assert item in prompt
    assert "T14: PASS" in prompt and "T14: FAIL" in prompt
    assert "note for each item" in prompt
    assert f"return the {subject}" in prompt


def test_pr_template(capsys):
    assert cli.main(["ci", "template", "pr"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line for line in lines if line.startswith("- [")] == [f"- [ ] {item}" for item in ITEMS]
