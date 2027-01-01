import json
import os
import sys
import time

req = json.load(sys.stdin)
if mark := os.environ.get("ECHO_MARK"):
    with open(mark, "a", encoding="utf-8") as f:
        f.write(req["operation"] + "\n")
time.sleep(float(os.environ.get("ECHO_SLEEP", "0")))
pages = [{"path": f"echo://{tag}", "version": "1", "timestamp": "2020-01-01", "tags": [tag], "topic": tag, "enforce": False,
          "body": f"Echo page for {tag}.\n"} for tag in req["tags"]]
print(json.dumps({"items": pages, "vocab": req["tags"]}))
