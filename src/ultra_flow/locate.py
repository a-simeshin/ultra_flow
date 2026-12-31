"""Find repositories under configured roots and activate a uf project for a session."""

import argparse
import sys
from pathlib import Path

from ultra_flow import config, project
from ultra_flow.lifecycle import _git


def add_locate(p: argparse.ArgumentParser) -> None:
    p.add_argument("name")


def locate(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    try:
        roots = config.load(p.state if p else None).get("locate.roots", ([], "default"))[0]
        if not isinstance(roots, list) or not all(isinstance(r, str) and r for r in roots):
            raise ValueError("locate.roots must be a list of paths")
        matches = set()
        name = args.name.casefold()
        for path in roots:
            root = (Path(args.project) / Path(path).expanduser()).resolve()
            for repo, dirs, _ in root.walk():
                if len(repo.relative_to(root).parts) == 3:
                    dirs.clear()
                elif ".git" in dirs:
                    dirs.remove(".git")
                if not (repo / ".git").exists():
                    continue
                if name in repo.name.casefold() or name in _git(repo, "config", "--local", "--get", "remote.origin.url", check=False).stdout.casefold():
                    matches.add(repo)
        for repo in sorted(matches):
            print(str(repo) + (" [uf]" if (repo / project.STATE).is_dir() else ""))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    return 0


def add_use(p: argparse.ArgumentParser) -> None:
    p.add_argument("path", type=Path)
    p.add_argument("--session", required=True)


def use(args: argparse.Namespace) -> int:
    from ultra_flow.hooks.gates import activate

    try:
        path = Path(args.project) / args.path.expanduser()
        if path.is_dir() and (p := project.find(path)):
            print(activate(p, args.session))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    return 0
