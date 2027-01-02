import subprocess
import sys
from pathlib import Path

TWINS = ("ru", "zh")


def last_commit(root: Path, path: Path) -> int:
    out = subprocess.run(["git", "log", "-1", "--format=%ct", "--", str(path)], cwd=root, capture_output=True, text=True, check=True).stdout
    return int(out.strip() or 0)


def stale(root: Path) -> list[str]:
    warnings = []
    for page in sorted((root / "docs/en").rglob("*.md")):
        rel = page.relative_to(root / "docs/en")
        if rel.parts[0] == "reference":  # Generated in English for all locales.
            continue
        source = last_commit(root, page)
        for lang in TWINS:
            twin = root / "docs" / lang / rel
            if not twin.exists():
                warnings.append(f"::warning file=docs/{lang}/{rel}::missing translation of docs/en/{rel}")
            elif source > last_commit(root, twin):
                warnings.append(f"::warning file=docs/{lang}/{rel}::docs/en/{rel} changed after its {lang} translation")
    return warnings


if __name__ == "__main__":
    for line in stale(Path(sys.argv[1] if len(sys.argv) > 1 else ".")):
        print(line)
