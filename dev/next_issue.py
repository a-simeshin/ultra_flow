"""Pick the next ready task issue and keep the `blocked` label in sync.

Usage: python3 dev/next_issue.py [--sync] [--all]
Issues labelled `deferred` are skipped. A task is ready when every issue in its "**Depends on:**" line is closed.
Order: milestone (01..12), then the key in the title (E8-01, E8-02, ...).
"""

import json
import re
import subprocess
import sys

REPO = "a-simeshin/ultra_flow"


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args, "--repo", REPO], capture_output=True, text=True, check=True).stdout


def main() -> int:
    issues = json.loads(gh("issue", "list", "--state", "all", "-L", "1000", "--json", "number,title,state,body,labels,milestone"))
    closed = {i["number"] for i in issues if i["state"] == "CLOSED"}
    tasks = []
    for i in issues:
        key = re.match(r"^E(\d+)-(\d+): ", i["title"])
        if i["state"] != "OPEN" or not key:
            continue
        line = re.search(r"\*\*Depends on:\*\*(.*)", i["body"] or "")
        deps = {int(n) for n in re.findall(r"#(\d+)", line.group(1))} if line else set()
        ready = deps <= closed
        labels = {lb["name"] for lb in i["labels"]}
        if "--sync" in sys.argv and ready == ("blocked" in labels):
            gh("issue", "edit", str(i["number"]), "--remove-label" if ready else "--add-label", "blocked")
        if "deferred" in labels:
            continue
        tasks.append(((i["milestone"] or {}).get("title", "99"), int(key.group(2)), i["number"], i["title"], ready, sorted(labels)))
    tasks.sort()
    ready = [t for t in tasks if t[4]]
    for t in ready if "--all" in sys.argv else ready[:1]:
        print(f"#{t[2]} {t[3]}  [{', '.join(t[5])}]")
    if not ready:
        print("no ready task" if tasks else "no open tasks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
