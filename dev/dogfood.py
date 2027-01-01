"""Run uf's own scanners on a pull request of this repository and print GitHub warning annotations.

The repository carries no product hooks, so this is the only place uf checks itself. It warns by default;
--strict exits 1 on any finding (used by the test that proves each check fires).
"""

import argparse
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from ultra_flow import scan
from ultra_flow.scan import b1, tokens
from ultra_flow.scan.diff import added_lines

LIMIT = 200
# T13 (Angry Tests) is left out: it is opt-in Strict and gave 566 warnings on one batch, noise nobody reads.
GROUPS = {"mock_framework": "T6", "call_assertion": "T6", "sleep": "T6", "output_log": "T12", "port_literal": "T10"}


def _git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True)


def _show(repo, head, path):
    try:
        return _git(repo, "show", f"{head}:{path}")
    except subprocess.CalledProcessError:
        return None


def _rules():
    with (Path(__file__).resolve().parents[1] / "packs/uf-python/stack.toml").open("rb") as stream:
        groups = tomllib.load(stream)["tokens"]
    return [dict(rule, group=g) for g, section in groups.items() if g in GROUPS for rule in section["rules"]]


def sizes(repo, base, head):
    for commit in _git(repo, "rev-list", "--no-merges", f"{base}..{head}").split():
        total = b1.count(repo, f"{commit}^", commit, {}).total
        if total > LIMIT:
            title = _git(repo, "log", "-1", "--format=%s", commit).strip()
            yield "B1", None, None, f"{commit[:8]} '{title}' changes {total} production lines (limit {LIMIT})"


def lines(repo, base, head):
    rules = _rules()
    for path, numbers in added_lines(repo, base, head).items():
        text = _show(repo, head, path)
        if text is None:
            continue
        numbers = set(numbers)
        if b1.is_test(path):
            for hit in tokens.find(path, text, numbers, rules):
                yield GROUPS[hit.group], path, hit.line, f"{hit.id} in an added test line"
        elif path.startswith("src/"):
            for item in scan.scan_file(path, text) or ():
                if item.line in numbers:
                    yield "B11", path, item.line, f"{item.kind} in production code"


def collected(repo, ref):
    """Test count of a ref, collected in a throwaway worktree so the checkout stays untouched."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "tree"
        _git(repo, "worktree", "add", "-q", "--detach", str(tree), ref)
        try:
            out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
                                 check=False, cwd=tree, capture_output=True, text=True).stdout
        finally:
            _git(repo, "worktree", "remove", "--force", str(tree))
    return sum(1 for line in out.splitlines() if "::" in line)


def counts(repo, base, head):
    before, after = collected(repo, base), collected(repo, head)
    if after < before:
        yield "T5", None, None, f"collected tests dropped from {before} to {after}"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--no-count", action="store_true", help="skip T5, which collects the suite twice")
    args = parser.parse_args(argv)
    base = _git(args.repo, "merge-base", args.base, args.head).strip()
    checks = [sizes, lines] + ([] if args.no_count else [counts])
    found = [item for check in checks for item in check(args.repo, base, args.head)]
    for principle, path, line, message in found:
        where = f" file={path},line={line}" if path else ""
        print(f"::warning{where}::{principle}: {message}")
    print(f"dogfood: {len(found)} finding(s)")
    return 1 if args.strict and found else 0


if __name__ == "__main__":
    sys.exit(main())
