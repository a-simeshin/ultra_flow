---
type: Reference
title: "Test Dependencies"
topic: python-testing-dependencies
version: 1
tags: [python, python312, testing, build]
---
# Part 12: Test Dependencies

```toml
[project.optional-dependencies]
test = [
    # Core
    "pytest>=8.3",
    "pytest-asyncio>=0.24",
    "pytest-mock>=3.14",

    # Run quality
    "pytest-randomly>=3.16",
    "pytest-xdist>=3.6",
    "pytest-timeout>=2.3",

    # HTTP / FastAPI
    "httpx>=0.28",
    "respx>=0.22",                # mocks httpx
    # "responses>=0.25",          # requests mocks (when using requests)

    # Real dependencies
    "testcontainers[postgres,redis,kafka]>=4.9",

    # Time
    "freezegun>=1.5",
    # "time-machine>=2.16",       # faster alternative to freezegun

    # Property-based
    "hypothesis>=6.122",

    # Snapshot
    "syrupy>=4.7",
    # "inline-snapshot>=0.18",    # alternative syrupy

    # Test data
    "polyfactory>=2.18",          # factories for Pydantic / dataclass
    "faker>=33.1",                # realistic data

    # Coverage
    "coverage[toml]>=7.6",
    "diff-cover>=9.2",
]
```
