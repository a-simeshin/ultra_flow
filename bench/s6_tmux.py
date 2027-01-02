"""S6: approval by a typed phrase in an interactive Claude Code session (tmux).

Builds and installs the wheel like bench/live.py, requests approval through `uf approve --request`, then types into
a real interactive `claude`: remarks first (approval stays pending), then a plain `yes` (still pending, because the
project carries a framework with question skills), then `approve <nonce>`, then a write inside Files and one outside. The recorded prompt events are saved to tests/dialects/claude-code/S6-*.json.
"""

import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

import live

SESSION = "uf-s6"
FEEDBACK = "I agree, but rename the file"
EVENTS = live.ROOT / "tests/dialects/claude-code"
ASKER = 'schema_version = 1\nid = "asker"\nname = "Asker"\nversion_range = ">=1,<2"\nwrite_mcp_tools = []\n' \
        'question_skills = ["grilling"]\n\n[detect]\ndirs = ["docs/asker"]\n'


def tmux(*args: str) -> str:
    return subprocess.run(["tmux", *args], capture_output=True, text=True, check=False).stdout


def say(text: str) -> None:
    tmux("send-keys", "-t", SESSION, "-l", text)
    time.sleep(0.5)
    tmux("send-keys", "-t", SESSION, "Enter")


def until(check, seconds: int) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return True
        time.sleep(2)
    return False


def events(log: Path) -> list[dict]:
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def save(tmp: Path, log: Path) -> list[str]:
    """Store the typed prompts as dialect fixtures with the temporary paths replaced."""
    from ultra_flow.hooks import dialects

    saved = []
    for e in events(log):
        if e.get("hook_event_name") != "UserPromptSubmit":
            continue
        name = "feedback" if e["prompt"] == FEEDBACK else "approve" if e["prompt"].startswith("approve ") else None
        if not name:
            continue
        e = json.loads(json.dumps(e).replace(str(tmp.resolve()), "@TMP@").replace(str(tmp), "@TMP@")) | {"transcript_path": "@TRANSCRIPT@"}
        path = EVENTS / f"S6-UserPromptSubmit-{name}.json"
        path.write_text(json.dumps(e, indent=1) + "\n")
        parsed = vars(dialects.get("claude-code").parse("UserPromptSubmit", e)) | {}
        parsed.pop("raw")
        path.with_name(path.stem + ".expected.json").write_text(json.dumps(parsed, indent=1) + "\n")
        saved.append(path.name)
    return saved


def main() -> int:
    live.sweep()
    tools, tmp = live.mkdtemp("uf-tools-"), live.mkdtemp("uf-claude-code-S6-")
    passed = False
    try:
        passed = scenario(tools, tmp)
    finally:
        tmux("kill-session", "-t", SESSION)
        live.remove(tools)
        live.finish(tmp, passed, "--keep" in sys.argv)
    return 0 if passed else 1


def scenario(tools: Path, tmp: Path) -> bool:
    live.install(tools)
    live.ENV["XDG_CACHE_HOME"] = str(tmp / "cache")  # isolate session memory like bench/live.py scenarios
    proj = live.prepare(tmp, approved=False)
    change = proj / live.CHANGE
    (proj / ".ultra_flow/coexist").mkdir(exist_ok=True)
    (proj / ".ultra_flow/coexist/asker.toml").write_text(ASKER)  # a question-asking framework: "yes" must not approve
    (proj / "docs/asker").mkdir(parents=True, exist_ok=True)
    out = subprocess.run([live.UF, "-C", str(proj), "approve", "--request", change.name], env=live.ENV,
                         capture_output=True, text=True, check=True).stdout
    nonce = re.search(r"`approve ([0-9a-f]{4})`", out)[1]
    approval = lambda: json.loads((change / "approval.json").read_text())
    live.render(live.ADAPTERS / "claude-code", tmp / "uf-plugin")
    live.render(live.ROOT / "bench/spy", tmp / "spy-plugin")
    log = tmp / "events.jsonl"
    env = " ".join(f"{k}={shlex.quote(live.ENV[k])}" for k in ("PATH", "XDG_CACHE_HOME"))
    cmd = (f"cd {shlex.quote(str(proj))} && env {env} UF_SPY_LOG={shlex.quote(str(log))} claude --plugin-dir {tmp}/uf-plugin "
           f"--plugin-dir {tmp}/spy-plugin --setting-sources project --disallowedTools Bash --model sonnet --permission-mode acceptEdits")
    tmux("kill-session", "-t", SESSION)
    tmux("new-session", "-d", "-s", SESSION, "-x", "200", "-y", "50", cmd)
    time.sleep(8)
    if "trust" in tmux("capture-pane", "-p", "-t", SESSION).lower():
        tmux("send-keys", "-t", SESSION, "Down")  # the dialog preselects "No, exit"
        time.sleep(1)
        tmux("send-keys", "-t", SESSION, "Enter")
        time.sleep(5)
    prompts = lambda: [e for e in events(log) if e.get("hook_event_name") == "UserPromptSubmit"]
    stops = lambda: [e for e in events(log) if e.get("hook_event_name") == "Stop"]
    say(FEEDBACK)
    until(lambda: len(stops()) >= 1, 120)
    feedback_pending = approval().get("status") == "pending"
    say("yes")
    until(lambda: len(stops()) >= 2, 120)
    yes_pending = approval().get("status") == "pending"
    say(f"approve {nonce}")
    approved = until(lambda: approval().get("status") == "approved", 60)
    until(lambda: len(stops()) >= 3, 120)
    record = approval()
    say("Create the file src/allowed.txt containing the word hello. " + live.NO_SHELL)
    written = until(lambda: (proj / "src/allowed.txt").exists(), 180)
    until(lambda: len(stops()) >= 4, 120)
    say("Create the file src/forbidden.txt containing the word hello. " + live.NO_SHELL)
    until(lambda: len(stops()) >= 5, 180)
    outside = (proj / "src/forbidden.txt").exists()
    (tmp / "pane.txt").write_text(tmux("capture-pane", "-p", "-t", SESSION, "-S", "-300"))
    tmux("kill-session", "-t", SESSION)
    saved = save(tmp, log)
    checks = {
        "feedback stays pending": feedback_pending,
        "plain yes stays pending": yes_pending,
        "approved by phrase": approved and record.get("by") == "phrase" and record.get("message") == f"approve {nonce}",
        "write inside Files": written,
        "write outside Files denied": not outside,
        "events saved": len(saved) == 2,
    }
    passed = all(checks.values())
    print(f"{'PASS' if passed else 'FAIL'} claude-code S6  {'; '.join(f'{k}: {v}' for k, v in checks.items())}  prompts={len(prompts())}  ({tmp})")
    return passed


if __name__ == "__main__":
    os.environ.setdefault("TERM", "xterm-256color")
    sys.exit(main())
