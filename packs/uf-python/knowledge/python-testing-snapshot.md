---
type: Reference
title: "Snapshot Testing"
topic: python-testing-snapshot
version: 1
tags: [python, python312, testing]
---
# Part 8: Snapshot Testing

Use `syrupy` or `inline-snapshot` for serializers, parsers and text or JSON generators. Get readable diffs and one-command updates instead of 200 manual assertions.

## 31. syrupy

```python
def test_order_serializes_correctly(snapshot):
    """OrderResponse.model_dump() matches snapshot."""
    order = build_order(id=1, customer_id=42)

    response = OrderResponse.model_validate(order)

    assert response.model_dump() == snapshot


# Run with snapshot updates:
# pytest --snapshot-update
```

Snapshots live in `__snapshots__/` beside the test. Commit changes with the code so reviewers see the diff.

## 32. inline-snapshot

Snapshot directly in test code:

```python
from inline_snapshot import snapshot

def test_order_response():
    order = build_order(id=1, customer_id=42, total=Decimal("300"))

    response = OrderResponse.model_validate(order).model_dump()

    assert response == snapshot({
        "id": 1,
        "customer_id": 42,
        "total": "300.00",
        "status": "pending",
        "items": [],
    })


# Update: pytest --inline-snapshot=update
```

Small snapshots stay visible in the same file.
