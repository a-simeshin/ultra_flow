---
type: Reference
title: "Unit Tests, Test Data and Assertions"
topic: python-testing-unit
version: 4
tags: [python, python312, testing, mocking, data]
---
# Unit Tests, Test Data and Assertions

## Fakes for what you own, mocks for interactions

Give an owned dependency (repository, clock, sender) a small in-memory fake
typed against a `Protocol`, and assert on end state. Mocks couple the test
to call details and break on behaviour-preserving refactors; keep them for
checking exactly how a call was made and for injecting failures, and
autospec them (Context7: unittest.mock autospec).

For time, prefer an injected clock; otherwise time-machine over freezegun
(Context7: time-machine comparison).

## Deterministic test data

Build models with polyfactory and override only the field the test is
about; for HTTP bodies use keyword-only builder functions with fixed valid
defaults. Defaults never call `uuid4()`, `datetime.now()` or `random`
directly. Use Faker's own `faker` fixture, which pytest-randomly reseeds per
test, not a session-wide `Faker` whose values depend on test order. Assert
on what the code did with generated input, not on the generated literal.

## Cases and snapshots

Check large outputs (serializers, rendered responses) as snapshots:
inline-snapshot for small values, syrupy for large ones, with timestamps and
generated ids excluded. Trade-off: an update command makes any output pass,
so commit snapshot changes with the code and review them like code.
Hypothesis properties add to example tests, they do not replace them.
