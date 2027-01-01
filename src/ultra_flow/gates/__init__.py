from collections.abc import Callable

from ultra_flow import config, modules, project
from ultra_flow.principles import config as principles


def evaluate_principle(p: project.Project, name: str, mid: str, check: Callable[[dict], dict]) -> dict | None:
    module = modules.discover(p.state)[mid]
    mode, source = config.load(p.state)[f"modules.{mid}.mode"]
    settings = principles.read(p.state)
    entry = settings.get("principles", {}).get(mid.upper(), {})
    if not entry.get("enabled", True) or entry.get("mode") == "off":
        return None
    if source == "default" or mode == "block":
        mode = entry.get("mode", "block" if entry.get("enabled") else mode)
    from ultra_flow import readiness

    if mid in readiness.RELAXED and mode == "block" and readiness.is_readiness(p, name):
        mode = "warn"
    return modules.evaluate(module, mode, lambda: check(settings), modules.report_path(p.state, name))
