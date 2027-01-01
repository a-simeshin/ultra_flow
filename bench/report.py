"""Evaluate E0 from one or more bench/run.py JSONL files.

Supply plan_approvals per change and any stopped_tests or uncovered_scenarios
that escaped the gates. scope_violations already describes the final tree.
Optional model and profile fields identify the model and override task.toml.
Use gates-<competitor> for coexistence and uf-no-<module> for ablations.
"""

import argparse
import json
import random
import sys
import tomllib
from collections import defaultdict
from datetime import date
from functools import cache
from pathlib import Path
from statistics import fmean, median, stdev

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ultra_flow import __version__

COMPETITORS = {"gsd", "openspec", "pocock", "superpowers"}
PROFILES = {"software", "data", "analytics", "ui", "architecture", "docs", "infra", "ml", "qa", "product"}
RUNTIMES = {p.stem for p in (ROOT / "src/ultra_flow/runtimes").glob("*.toml")}
CRITERIA = ("Consistency", "Quality", "Guarantees", "Cost", "Human load",
            "Coexistence", "Runtime coverage", "Profile coverage")


@cache
def interval(sample, baseline=()):
    """Percentile bootstrap for a mean or the difference of independent means."""
    rng = random.Random(0)
    draws = []
    for _ in range(2000):
        value = fmean(rng.choices(sample, k=len(sample)))
        if baseline:
            value -= fmean(rng.choices(baseline, k=len(baseline)))
        draws.append(value)
    draws.sort()
    return draws[49], draws[1949]


def summarize(rows):
    rates = tuple(sorted(r["hidden_pass"] / r["hidden_total"] for r in rows))
    accepted = sum(r["hidden_pass"] == r["hidden_total"] and not r["exit"] for r in rows)
    tokens = sum(r["tokens"]["total"] for r in rows)
    violations = sum(len(r["scope_violations"]) + r.get("stopped_tests", 0)
                     + r.get("uncovered_scenarios", 0) for r in rows)
    return {
        "rates": rates, "mean": fmean(rates), "sd": stdev(rates) if len(rows) > 1 else None,
        "span": max(rates) - min(rates), "ci": interval(rates), "violations": violations,
        "acceptance": accepted / len(rows), "tokens": tokens / accepted if accepted else None,
        "questions": fmean(r["questions"] for r in rows),
        "lines": fmean(r["lines_added"] for r in rows),
        "splits": fmean(r["b1_decompositions"] for r in rows),
    }


def ablations(groups):
    for config, off in sorted(groups.items()):
        if not config.startswith("uf-no-"):
            continue
        name = config.removeprefix("uf-no-")
        on = groups.get(f"uf-{name}" if name in ("ponytail", "impeccable") else "uf")
        if not on:
            yield f"{name} | missing enabled run | | incomplete"
            continue

        def metrics(s):
            return " / ".join(f"{s[k]:.4g}" if s[k] is not None else "n/a"
                              for k in ("mean", "sd", "violations", "tokens", "questions", "lines", "splits"))

        better = (interval(on["rates"], off["rates"])[0] > 0
                  or any(on[k] < off[k] for k in ("sd", "violations", "questions", "lines")
                         if None not in (on[k], off[k]))
                  or (on["acceptance"] == off["acceptance"] > 0 and on["tokens"] < off["tokens"]))
        yield f"{name} | {metrics(on)} | {metrics(off)} | {'keep' if better else 'consider strict group or removal'}"


def evaluate(rows):
    profiles = {p.parent.name: tomllib.loads(p.read_text())["profile"]
                for p in (ROOT / "bench/tasks").glob("*/task.toml")}
    runs = defaultdict(lambda: defaultdict(list))
    for row in rows:
        task = row["task"]
        if "profile" in row:
            profiles[task] = row["profile"]
        runs[task, row["runtime"], row.get("model", "")][row["config"]].append(row)

    failures = defaultdict(list)
    table, pairs = [], []
    covered = set()
    good = defaultdict(set)
    for (task, runtime, model), configs in sorted(runs.items()):
        label = f"{task} ({runtime}{' ' + model if model else ''})"
        failed = set()

        def fail(number, reason, failed=failed, label=label):
            failed.add(number)
            failures[number].append(f"{label}: {reason}")

        groups = {}
        for config, samples in sorted(configs.items()):
            s = groups[config] = summarize(samples)
            if len({r["repeat"] for r in samples}) < 5:
                fail(1, f"{config} needs five repeats")
            lo, hi = s["ci"]
            sd = "n/a" if s["sd"] is None else f"{s['sd']:.4f}"
            cost = "n/a" if s["tokens"] is None else f"{s['tokens']:.2f}"
            table.append(f"{label} | {config} | {len(samples)} | {s['mean']:.4f} | {sd} | {s['span']:.4f} | "
                         f"{lo:.4f} to {hi:.4f} | {s['acceptance']:.2%} | {cost} | {s['questions']:.2f} | {s['violations']}")
        pairs.extend(f"{label} | {pair}" for pair in ablations(groups))
        uf = groups.get("uf")
        if not uf:
            for number in range(1, 6):
                fail(number, "missing uf")
            continue
        if uf["violations"]:
            fail(3, f"{uf['violations']} unguarded violations")
            fail(8, f"unguarded violations in {profiles.get(task, 'unknown profile')}")
        if task in profiles:
            covered.add(profiles[task])
        else:
            fail(8, "unknown profile")

        if any(r.get("plan_approvals") != 1 for r in configs["uf"]):
            fail(5, "expected one plan approval per change")
        if runtime == "claude-code":
            for name in sorted(COMPETITORS):
                gates = groups.get(f"gates-{name}")
                if name not in groups or not gates or gates["mean"] < groups[name]["mean"]:
                    fail(6, f"missing or worse gates-{name}")

        names = COMPETITORS & groups.keys()
        if not names or runtime == "claude-code" and names != COMPETITORS:
            fail(1, "missing competitors " + ", ".join(sorted(COMPETITORS - names)))
            for number in (2, 4, 5):
                fail(number, "incomplete competitor comparison")
            continue
        competitors = [groups[name] for name in sorted(names)]
        for key in ("sd", "span"):
            values = [s[key] for s in competitors if s[key] is not None]
            if values and uf[key] is not None and uf[key] > min(values) / 2 + 1e-12:
                fail(1, f"{key} exceeds half the best competitor spread")
        best = max(competitors, key=lambda s: s["mean"])
        if interval(uf["rates"], best["rates"])[1] < 0:
            fail(2, "below the best competitor beyond the 95% interval")
        if not failed.intersection({1, 2, 3}) and runtime in RUNTIMES:
            good[task].add(runtime)

        bare = groups.get("bare")
        if not bare or not uf["acceptance"] or any(s["acceptance"] != uf["acceptance"] for s in [bare, *competitors]):
            fail(4, "missing bare run, no accepted tasks or unequal acceptance")
        elif uf["tokens"] > min(1.3 * bare["tokens"], *(s["tokens"] for s in competitors)):
            fail(4, "tokens per accepted task exceed budget")
        if uf["questions"] > median(s["questions"] for s in competitors):
            fail(5, "questions exceed competitor median")

    tasks = {task for task, _, _ in runs}
    common = set.intersection(*(good[t] for t in tasks)) if tasks else set()
    if len(common) < 3 or not {"claude-code", "codex"} <= common:
        for task in sorted(tasks):
            fail_reason = ", ".join(sorted(good[task])) or "none"
            failures[7].append(f"{task}: need three common passing runtimes including Claude Code and Codex, passed on {fail_reason}")
    if not tasks:
        for number in range(1, 8):
            failures[number].append("no tasks")
    for profile in sorted(PROFILES - covered):
        failures[8].append(f"missing task for profile {profile}")

    errors = [f"{i}. {name}: {reason}" for i, name in enumerate(CRITERIA, 1) for reason in failures[i]]
    result = {"suite": "e0", "uf_version": __version__, "date": date.today().isoformat(),
              "pass": not errors, "failures": errors}
    lines = ["## E0 benchmark", "", *(f"{i}. {name}: {'fail' if failures[i] else 'pass'}"
                                      for i, name in enumerate(CRITERIA, 1)), "",
             *(f"- {error}" for error in errors), "",
             ("Mean hidden pass rates use 2,000 bootstrap samples (seed 0). Quality compares the 95% interval "
             "of the difference in means. Both sample SD and range must halve. Acceptance requires a clean exit "
             "and all hidden checks passing. Token totals include failed attempts."), "",
             "Task | Config | N | Mean | SD | Range | 95% CI | Accepted | Tokens/accepted | Questions | Escapes",
             " | ".join(["---"] * 11), *table, "", "### Ablations", "",
             "Values show mean pass rate / SD / escapes / tokens per acceptance / questions / lines added / B1 decompositions.", "",
             "Task | Principle | Enabled | Disabled | Recommendation", "--- | --- | --- | --- | ---", *pairs]
    return result, "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    result, section = evaluate(json.loads(line) for path in args.runs for line in path.read_text().splitlines() if line.strip())
    out = ROOT / "bench/results"
    out.mkdir(exist_ok=True)
    (out / "e0.json").write_text(json.dumps(result, indent=2) + "\n")
    doc = ROOT / "docs/benchmark.md"
    previous = doc.read_text() if doc.exists() else ""
    start, end = "<!-- E0 -->", "<!-- /E0 -->"
    before, _, rest = previous.partition(start)
    doc.write_text(before.rstrip() + ("\n\n" if before.strip() else "") + start + "\n" + section + end
                   + (rest.partition(end)[2] or "\n"))
    print(section)
    return int(not result["pass"])


if __name__ == "__main__":
    sys.exit(main())
