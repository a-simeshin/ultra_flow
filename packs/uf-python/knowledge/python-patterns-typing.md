---
type: Reference
title: "Type System"
topic: python-patterns-typing
version: 2
tags: [python, python312, code, typing]
---
# Type System

## One checker, strict, in CI

Run exactly one type checker and make it gate CI: the pack runs ty (stable
since 1.0, December 2026); keep mypy or Pyright instead when the team already
owns that setup. Two checkers disagree on edge cases and the team ends up
silencing both. Annotate every public function, including `-> None`. On an
existing codebase, start from a diagnostic baseline so CI fails only on new
errors, rather than turning strictness off.

## No `Any` at the edges

`Any` switches checking off for everything it touches. Type untrusted input
(JSON, queue messages) as `object` or a `TypedDict`, then validate it into a
real type at the boundary (Pydantic, or an explicit check). A suppression
comment names the rule it silences and why, in the checker's own syntax.

## Protocol for injected dependencies, ABC for shared code

Type a dependency a service receives (repository, clock, sender) as a
`Protocol`: any implementation, including a test fake, fits without
inheriting from it. Use an ABC only when subclasses share real code (a
template method). The trade-off: a Protocol is not checked at runtime unless
marked `@runtime_checkable`, and then only for attribute names, not
signatures.

## Closed unions with exhaustive `match`

Model a closed set of outcomes as a union of frozen dataclasses and end the
`match` with `assert_never`: adding a variant then fails type checking at
every `match` that forgot it, instead of falling through at runtime. Make
the dataclasses `kw_only` so a defaulted tag field may precede required ones.

```python
from dataclasses import dataclass
from typing import Literal, assert_never


@dataclass(frozen=True, slots=True, kw_only=True)
class Success:
    kind: Literal["success"] = "success"
    value: int


@dataclass(frozen=True, slots=True, kw_only=True)
class Failure:
    kind: Literal["failure"] = "failure"
    error: str


type Result = Success | Failure


def describe(result: Result) -> str:
    match result:
        case Success(value=v):
            return f"got {v}"
        case Failure(error=e):
            return f"error: {e}"
        case _:
            assert_never(result)


assert describe(Success(value=1)) == "got 1"
assert describe(Failure(error="boom")) == "error: boom"
```

## Annotations that are read at runtime

Pydantic, FastAPI and dataclasses read annotations at runtime. Never import a
type they need only under `if TYPE_CHECKING:`; that block is for types the
checker alone uses, such as breaking an import cycle. Do not add
`from __future__ import annotations` to new code: Python 3.14 evaluates
annotations lazily without it, and the import is deprecated. Keep it only in
modules that must support 3.13 or older and do not feed runtime-annotation
libraries.
