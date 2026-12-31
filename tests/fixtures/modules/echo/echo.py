# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
import json
import sys

req = json.load(sys.stdin)
print(json.dumps({"verdict": "fail" if req["params"].get("fail") else "pass", "reason": f"echo {req['module']}", "context": req["mode"]}))
