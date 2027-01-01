---
type: Reference
title: "Property-Based Testing (Hypothesis)"
topic: python-testing-property
version: 2
tags: [python, python312, testing]
---
# Property-Based Testing (Hypothesis)

## Where a property beats examples

Write a property when you can state a rule that holds for every input.
Hypothesis then searches for a counterexample and shrinks it to the smallest
failing input:

- round trip: `from_json(to_json(x)) == x` (serializers, parsers, DTO mapping)
- idempotence: `f(f(x)) == f(x)` (normalizers, migrations, upserts)
- invariants: the order total equals the sum of its lines
- symmetry or monotonicity where the domain has it

```python
@given(st.decimals(min_value=0, max_value=Decimal("1000000"), places=2))
@example(Decimal("0.00"))
def test_money_json_round_trip(amount: Decimal) -> None:
    assert from_json(to_json(amount)) == amount


@given(st.text())
def test_normalize_email_is_idempotent(value: str) -> None:
    once = normalize_email(value)
    assert normalize_email(once) == once
```

Keep example-based tests for business cases a reader must see spelled out;
properties complement them.

## Reproducible in CI without extra settings

Hypothesis loads its built-in `ci` profile whenever the `CI` variable is
set: derandomized, no deadline, and it prints the blob to reproduce a
failure. Do not scatter `deadline=None` or `max_examples` over single tests
to make CI stable; that profile already does it.

## Keep failures as `@example`, not as a committed database

Add `.hypothesis/` to `.gitignore`. When Hypothesis finds a bug, copy the
shrunk input into an `@example` on the test, so the case runs on every
machine and survives changes to the strategy. Committing
`.hypothesis/examples/` only works with Hypothesis pinned to an exact
version; a team that wants shared failures uses a network-backed example
database instead.
