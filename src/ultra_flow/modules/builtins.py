"""Built-in modules: the same request and verdict dicts as external ones, called in process or via uf module run."""

import json
import sys

from ultra_flow.contract import model


def scope(req: dict) -> dict:
    allowed = model.files(req["contract"]) if req.get("contract") else []
    outside = [p for p in req.get("paths", []) if p not in allowed]
    if not outside:
        return {"verdict": "pass"}
    return {"verdict": "fail", "reason": f"uf: {', '.join(outside)} outside Files of change {req.get('change')} ({', '.join(allowed)})",
            "findings": [{"path": p, "line": 0, "message": "outside Files"} for p in outside]}


BUILTINS = {"scope": scope}


def main(module_id: str) -> int:
    if module_id not in BUILTINS:
        print(json.dumps({"verdict": "fail", "reason": f"uf: no built-in module {module_id!r}"}))
        return 0
    print(json.dumps(BUILTINS[module_id](json.loads(sys.stdin.read() or "{}"))))
    return 0
