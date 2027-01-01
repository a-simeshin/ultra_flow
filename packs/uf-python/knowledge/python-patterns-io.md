---
type: Reference
title: "I/O & Resources"
topic: python-patterns-io
version: 1
tags: [python, python312, io]
---
# Part 6: I/O & Resources

## 21. pathlib over os.path

`pathlib.Path`: the only API for files and paths.

```python
# BAD: os.path: unreadable string operations
import os

config_path = os.path.join(os.path.dirname(__file__), "..", "config", "app.yaml")
if os.path.exists(config_path):
    with open(config_path, "r") as f:
        data = f.read()


# GOOD: pathlib: cross-platform object API
from pathlib import Path

CONFIG_DIR: Final[Path] = Path(__file__).parent.parent / "config"

def load_config(name: str = "app.yaml") -> str:
    config_path = CONFIG_DIR / name
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration not found: {config_path}")
    return config_path.read_text(encoding="utf-8")
```

**Useful methods:**
```python
path = Path("/data/reports/2024")

path.mkdir(parents=True, exist_ok=True)  # Create parent directories
path.iterdir()                           # Iterate over contents
path.glob("*.csv")                       # Find files
path.rglob("**/*.py")                    # Search recursively
path.suffix                              # ".csv"
path.stem                                # "report"
path.with_suffix(".json")                # Replace extension
path.read_text(encoding="utf-8")
path.write_text(data, encoding="utf-8")
path.read_bytes()
path.write_bytes(data)
```

## 22. Context Managers: required for resources

```python
# BAD: Manual management risks forgetting cleanup
def export_data(data: list[dict], path: Path) -> None:
    f = open(path, "w")
    try:
        json.dump(data, f)
    finally:
        f.close()  # An exception in close() may leave the file open


# GOOD: with: automatic cleanup
def export_data(data: list[dict[str, object]], path: Path) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
```

**Custom context manager with contextlib:**
```python
from contextlib import contextmanager, asynccontextmanager
from collections.abc import Iterator, AsyncIterator
import time

@contextmanager
def measure_time(operation: str) -> Iterator[None]:
    """Measure operation duration."""
    start = time.perf_counter()
    try:
        yield
    finally:
        elapsed = time.perf_counter() - start
        logger.info("operation_completed", operation=operation, elapsed_ms=elapsed * 1000)


@asynccontextmanager
async def db_transaction(session: AsyncSession) -> AsyncIterator[AsyncSession]:
    """Transaction with automatic rollback on failure."""
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
```
