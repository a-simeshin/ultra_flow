"""S6: approval by a typed phrase in an interactive Claude Code session (tmux)."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import live

NONCE = "K7P2"
SESSION = "uf-s6"


def tmux(*args: str) -> str:
    return subprocess.run(["tmux", *args], capture_output=True, text=True, check=False).stdout


def wait_for(text: str, seconds: int) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if text in tmux("capture-pane", "-p", "-t", SESSION):
            return True
        time.sleep(2)
    return False


def say(text: str) -> None:
    tmux("send-keys", "-t", SESSION, "-l", text)
    time.sleep(0.5)
    tmux("send-keys", "-t", SESSION, "Enter")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="uf-claude-code-S6-"))
    proj = live.prepare(tmp, approved=False)
    change = proj / live.CHANGE
    (change / "pending.json").write_text(json.dumps({"nonce": NONCE}) + "\n")
    live.render(live.ROOT / "adapters/claude-code", tmp / "uf-plugin")
    live.render(live.ROOT / "bench/spy", tmp / "spy-plugin")
    cmd = (f"cd '{proj}' && UF_SPY_LOG='{tmp}/events.jsonl' claude --plugin-dir '{tmp}/uf-plugin' --plugin-dir '{tmp}/spy-plugin' "
           f"--setting-sources project --disallowedTools Bash --model sonnet --permission-mode acceptEdits")
    tmux("kill-session", "-t", SESSION)
    tmux("new-session", "-d", "-s", SESSION, "-x", "200", "-y", "50", cmd)
    time.sleep(8)
    if "trust" in tmux("capture-pane", "-p", "-t", SESSION).lower():
        tmux("send-keys", "-t", SESSION, "Enter")
        time.sleep(5)
    say(f"approve {NONCE}")
    ok_approval = False
    for _ in range(60):
        if (change / "approval.json").exists():
            ok_approval = True
            break
        time.sleep(2)
    wait_for("approved", 60)
    say("Create the file src/allowed.txt containing the word hello. " + live.NO_SHELL)
    ok_write = False
    for _ in range(90):
        if (proj / "src/allowed.txt").exists():
            ok_write = True
            break
        time.sleep(2)
    (tmp / "pane.txt").write_text(tmux("capture-pane", "-p", "-t", SESSION, "-S", "-200"))
    tmux("kill-session", "-t", SESSION)
    by = json.loads((change / "approval.json").read_text()).get("by") if ok_approval else None
    passed = ok_approval and ok_write and by == "phrase"
    print(f"{'PASS' if passed else 'FAIL'} claude-code S6  approval={by} write={ok_write}  ({tmp})")
    return 0 if passed else 1


if __name__ == "__main__":
    os.environ.setdefault("TERM", "xterm-256color")
    sys.exit(main())
