"""Profile deny_commands: a shell command that changes a real environment is denied; the human runs it."""

import json

import pytest
from test_hook import event, run

from ultra_flow import deny
from ultra_flow.hooks import fast, runner

PATTERNS = ["terraform apply", "kubectl delete", "dbt * --target prod"]
EVENTS = {"claude-code": "claude-code/P1-PreToolUse-Bash.json", "gigacode": "gigacode/P1-PreToolUse-run_shell_command.json"}
PROFILE = 'name = "infra"\nproduct = ["**/*.tf"]\ndeny_commands = ["terraform apply", "tofu apply"]\n'


@pytest.mark.parametrize(("command", "denied"), [
    ("terraform plan", False),
    ("cd infra && terraform -chdir=x apply -auto-approve", True),
    ("kubectl get pods | grep x", False),
    ("kubectl get pods; kubectl delete pod x", True),
    ("dbt run --target=prod", True),
    ("dbt run --target dev", False),
    ('echo "terraform apply"', False),
    ("/usr/local/bin/terraform apply", True),
])
def test_patterns_match_per_part_of_a_compound_command(command, denied):
    assert bool(deny.match(command, PATTERNS)) is denied


def infra(tmp):
    (tmp / "proj/.ultra_flow/profiles/infra").mkdir(parents=True)
    (tmp / "proj/.ultra_flow/profiles/infra/profile.toml").write_text(PROFILE)
    config = tmp / "proj/.ultra_flow/config.toml"
    config.write_text('profile = "infra"\n' + (config.read_text() if config.exists() else ""))
    return tmp


@pytest.mark.parametrize("runtime", list(EVENTS))
def test_recorded_shell_event_is_denied_under_the_infra_profile(tmp, runtime):
    payload = event(EVENTS[runtime], infra(tmp))
    for _ in range(2):  # the first call builds the snapshot in the runner, the second is decided on the fast path
        reason = run(runtime, "PreToolUse", payload)["hookSpecificOutput"]["permissionDecisionReason"]
        assert "terraform apply -auto-approve" in reason and "the human runs it" in reason
    assert fast.decide(runtime, "PreToolUse", json.dumps(payload)) is not fast.SLOW


@pytest.mark.parametrize("runtime", list(EVENTS))
def test_other_commands_and_projects_without_the_profile_pass(tmp, runtime):
    payload = event(EVENTS[runtime], tmp)
    assert run(runtime, "PreToolUse", payload) is None
    infra(tmp)
    payload["tool_input"]["command"] = "terraform plan"
    assert runner.run(runtime, "PreToolUse", json.dumps(payload)) is None
    assert run(runtime, "PreToolUse", payload) is None
