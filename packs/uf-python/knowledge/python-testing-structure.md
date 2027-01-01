---
type: Reference
title: "Test Cases and Assertions"
topic: python-testing-structure
version: 2
tags: [python, python312, testing]
---
# Test Cases and Assertions

## Plain functions and plain assert

Write tests as module-level functions with plain `assert`; pytest rewrites
the assert to show both sides. Use a class only to share fixtures or marks
across a few tests, not to mirror the class under test: nested test classes
add indentation and no isolation.

Compare whole structures, so one failure shows the full diff:

```python
assert response.json() == {"id": 1, "status": "pending", "total": "300.00"}
```

Compare money as `Decimal` exactly; use `pytest.approx` only for floats
such as ratios and scores. Check an exception's message with
`pytest.raises(ValueError, match="must be positive")`: the type alone passes
when the wrong branch raises the same type.

## Tables of cases: parametrize with ids

When cases differ only in data, use one parametrized test with a readable id
per case. Strict mode (see the config page) rejects duplicate ids, so the
report names each case once.

```python
@pytest.mark.parametrize(
    ("email", "expected"),
    [
        pytest.param("user@example.com", True, id="standard"),
        pytest.param("userexample.com", False, id="missing-at"),
        pytest.param(" user@example.com", False, id="leading-space"),
    ],
)
def test_validate_email(email: str, expected: bool) -> None:
    assert validate_email(email) is expected
```

When the cases are only known at run time (rows from a fixture file, items
of a response), use pytest 9 subtests instead of parametrize.

## Snapshots for large outputs

Serializer output, generated text and rendered responses are cheaper to
check as a snapshot than as dozens of field asserts. Use inline-snapshot for
small values, so the expected value stays in the test, and syrupy for large
ones. Exclude volatile fields (timestamps, generated ids) before comparing,
or every run produces a diff.

```python
def test_order_response_inline() -> None:
    body = order_response()
    del body["created_at"]
    assert body == snapshot({"id": 1, "total": "300.00", "status": "pending"})


def test_order_response_file(snapshot) -> None:  # syrupy fixture
    assert order_response() == snapshot(exclude=props("created_at"))
```

Trade-off: an update command makes a snapshot pass whatever the output is.
Commit snapshot changes with the code and review them in the pull request
like code; a snapshot diff nobody reads is a test nobody runs.
inline-snapshot does not rewrite values in CI, so a stale snapshot fails
there.
