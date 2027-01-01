"""Gate warm PreToolUse latency for each runtime on an approved fixture."""

import json
import shutil
import tempfile
from pathlib import Path

from ultra_flow import approval, doctor

TESTS = Path(__file__).resolve().parents[1] / "tests"


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(TESTS / "fixtures/projects/minimal", root / "proj")
        state = root / "proj/.ultra_flow"
        approval.request(state, "demo-k3f9")
        approval.record(state, "demo-k3f9", "command", "bench")

        def event(path):
            return json.loads((TESTS / "dialects" / path).read_text(encoding="utf-8").replace("@TMP@", json.dumps(tmp)[1:-1]))

        # Both dialects use the same schema. Only GigaCode recorded a read.
        read = event("gigacode/S5-PreToolUse-read_file.json")
        failed = False
        for runtime, (write_tool, read_tool) in doctor.TOOLS.items():
            write = event(f"{runtime}/S1-PreToolUse-{write_tool}.json")
            read.update(tool_name=read_tool, cwd=write["cwd"])
            over = doctor.measure(runtime, write, read, root / "cache", fixture=True) > doctor.BUDGET_MS
            if over:  # a burst of slow runs on a shared CI VM moves p95 once; a regression moves it every time
                print(f"{runtime}: over budget, measuring again", flush=True)
                over = doctor.measure(runtime, write, read, root / "cache", fixture=True) > doctor.BUDGET_MS
            failed |= over
        # profile deny_commands: a shell command is decided from the snapshot too
        (state / "profiles/infra").mkdir(parents=True)
        (state / "profiles/infra/profile.toml").write_text('name = "infra"\ndeny_commands = ["terraform apply"]\n')
        config = state / "config.toml"
        config.write_text('profile = "infra"\n' + (config.read_text() if config.exists() else ""))
        for runtime, tool in (("claude-code", "Bash"), ("gigacode", "run_shell_command")):
            shell = event(f"{runtime}/P1-PreToolUse-{tool}.json")
            plan = dict(shell, tool_input={"command": "terraform plan"})
            failed |= doctor.measure(runtime, shell, plan, root / "cache") > doctor.BUDGET_MS
        return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
