---
type: Reference
title: "Test Data"
topic: python-testing-test-data
version: 2
tags: [python, python312, testing, data]
---
# Test Data

## One factory approach, deterministic values

Build domain and Pydantic models with polyfactory (see the fixtures page)
and override only the field the test is about. For HTTP request bodies use
keyword-only builder functions with fixed, valid defaults:

```python
def build_order_request(
    *, customer_id: int = 1, quantity: int = 2, price: str = "100.00"
) -> dict[str, object]:
    """Valid body for POST /orders; tests override only what they check."""
    return {
        "customer_id": customer_id,
        "items": [{"product_id": 1, "quantity": quantity, "price": price}],
    }


def test_zero_quantity_is_rejected(client) -> None:
    body = build_order_request(quantity=0)
    ...
```

Defaults never call `uuid4()`, `datetime.now()` or `random` directly: a
failure must reproduce from the seed alone. Do not keep a second, hand-rolled
builder for a model polyfactory already covers; two factories drift apart.

## Realistic data: Faker's own fixture

Use the `faker` fixture that the Faker package registers with pytest. It is
reseeded before every test, and pytest-randomly derives that seed from the
run's seed, so a failing value repeats with `--randomly-seed`. Override
`faker_locale` or `faker_seed` fixtures when needed; do not define your own
session-wide `Faker` with a global seed, which makes values depend on test
order.

Trade-off: realistic names and emails find encoding and length bugs that
`"test"` strings miss, but they make expected values harder to read. Assert
on what the code did with the input, not on the generated literal.
