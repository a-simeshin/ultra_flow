"""Change contract v1: the only file the gates read (.ultra_flow/changes/<name>/contract.json)."""

MODES = {"owner", "gates", "off"}
CLASSES = {"Research", "XS", "S", "M", "L"}
SOURCES = {"openspec", "manual"}


def validate(c: dict) -> list[str]:
    problems = []

    def need(key: str, kind: type | tuple[type, ...], where: dict = c, at: str = "") -> bool:
        if not isinstance(where.get(key), kind):
            problems.append(f"{at}{key}: expected {kind}")
            return False
        return True

    need("schema_version", int)
    need("name", str)
    for key, allowed in (("mode", MODES), ("class", CLASSES), ("source", SOURCES)):
        if c.get(key) not in allowed:
            problems.append(f"{key}: {c.get(key)!r} not in {sorted(allowed)}")
    if "skip_specs" in c:
        need("skip_specs", bool)
    if "knowledge_exceptions" in c and not (isinstance(c["knowledge_exceptions"], list)
                                            and all(isinstance(x, str) for x in c["knowledge_exceptions"])):
        problems.append("knowledge_exceptions: expected a list of topics")
    need("limits", dict)
    need("plan_hash", (str, type(None)))
    need("base_sha", (str, type(None)))
    need("issue", (str, type(None)))
    if c.get("kind", "change") not in ("change", "readiness"):
        problems.append(f"kind: {c.get('kind')!r} not in ['change', 'readiness']")
    fixes = c.get("fixes", [])
    if not isinstance(fixes, list) or not all(isinstance(x, str) and x.startswith("A") for x in fixes):
        problems.append("fixes: expected a list of Level A principle ids")
    elif c.get("kind") == "readiness" and not fixes:
        problems.append("fixes: a readiness change names the Level A principles it fixes")
    if need("scenarios", list):
        for i, s in enumerate(c["scenarios"]):
            for key in ("name", "source"):
                need(key, str, s, f"scenarios[{i}].")
    if need("tasks", list):
        ids = set()
        for i, t in enumerate(c["tasks"]):
            at = f"tasks[{i}]."
            need("id", str, t, at)
            need("title", str, t, at)
            for key in ("files", "tests", "depends"):
                if need(key, list, t, at) and not all(isinstance(x, str) for x in t[key]):
                    problems.append(f"{at}{key}: expected strings")
            estimate = t.get("estimate_lines", 0)
            if type(estimate) is not int or estimate < 0:
                problems.append(f"{at}estimate_lines: expected a non-negative integer")
            ids.add(t.get("id"))
        for i, t in enumerate(c["tasks"]):
            problems += [f"tasks[{i}].depends: unknown task {d!r}" for d in t.get("depends") or [] if d not in ids]
    return problems


def files(c: dict) -> list[str]:
    return sorted({f for t in c["tasks"] for f in t["files"]})
