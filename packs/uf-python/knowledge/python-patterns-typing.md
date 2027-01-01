---
type: Reference
title: "Types and Data Models"
topic: python-patterns-typing
version: 4
tags: [python, python312, code, typing, data]
---
# Types and Data Models

## One checker, gating CI, with a baseline

The pack runs ty; keep mypy or Pyright when the team already owns that
setup, but run exactly one: two checkers disagree on edge cases and the team
ends up silencing both. On an existing codebase, commit a diagnostic
baseline so CI fails only on new errors instead of lowering strictness
(Context7: ty baseline).

## Annotations read at runtime

Pydantic, FastAPI and dataclasses evaluate annotations at runtime. A type
imported only under `if TYPE_CHECKING:` passes the checker and fails at
import or request time in these libraries. The 3.14 annotation changes are
in Python's "What's new in 3.14".

## Dataclass inside, Pydantic at the boundary

Default internal value objects to `@dataclass(frozen=True, slots=True,
kw_only=True)` (the opposite of the dataclass defaults): no silent mutation,
no positional mix-ups. `slots` breaks `functools.cached_property`. Use
Pydantic models only where data crosses a trust boundary (HTTP, queues,
settings), where validation pays for its cost.
