---
type: Reference
title: "Parametrization"
topic: python-testing-parametrize
version: 1
tags: [python, python312, testing]
---
# Part 4: Parametrization

## 14. parametrize instead of copy and paste

One test with many inputs. Equivalent to JUnit `@ParameterizedTest`.

```python
# BAD: 10 identical tests
def test_validate_email_valid_standard():
    assert validate_email("user@example.com") is True

def test_validate_email_valid_short():
    assert validate_email("a@b.co") is True

def test_validate_email_missing_at():
    assert validate_email("userexample.com") is False
# ... another 7


# GOOD: parametrize with meaningful ids
@pytest.mark.parametrize(
    ("email", "expected"),
    [
        pytest.param("user@example.com", True, id="standard"),
        pytest.param("a@b.co", True, id="minimal-valid"),
        pytest.param("user+tag@example.com", True, id="with-plus-tag"),
        pytest.param("userexample.com", False, id="missing-at"),
        pytest.param("@example.com", False, id="missing-local-part"),
        pytest.param("user@", False, id="missing-domain"),
        pytest.param("", False, id="empty"),
        pytest.param(" user@example.com ", False, id="with-whitespace"),
    ],
)
def test_validate_email(email: str, expected: bool) -> None:
    """Validate email across inputs."""
    assert validate_email(email) is expected
```

⚠️ **id is required**. Without IDs, CI reports show `test_validate_email[user@example.com-True]`,
with IDs, `test_validate_email[standard]` is easier to read.

## 15. parametrize with marks

```python
@pytest.mark.parametrize(
    ("amount", "balance", "expected"),
    [
        pytest.param(Decimal("10"), Decimal("100"), Decimal("90"), id="happy_path"),
        pytest.param(Decimal("0"), Decimal("100"), Decimal("100"), id="zero_amount"),
        pytest.param(
            Decimal("-5"),
            Decimal("100"),
            None,
            id="negative_rejected",
            marks=pytest.mark.xfail(reason="negative amount validation TBD", strict=True),
        ),
        pytest.param(
            Decimal("1000000"),
            Decimal("100"),
            None,
            id="insufficient_funds",
            marks=pytest.mark.skip(reason="requires limit-checker"),
        ),
    ],
)
def test_withdraw(amount, balance, expected): ...
```

## 16. Parametrize multiple arguments

Each `@pytest.mark.parametrize` multiplies the cases:

```python
# 3 × 2 = 6 tests automatically
@pytest.mark.parametrize("currency", ["USD", "EUR", "RUB"])
@pytest.mark.parametrize("amount", [Decimal("10"), Decimal("100")])
def test_money_construction(currency: str, amount: Decimal) -> None:
    money = Money(amount=amount, currency=currency)
    assert money.amount == amount
    assert money.currency == currency
```

## 17. Indirect parametrize: parametrized fixtures

```python
@pytest.fixture
def order_in_status(request) -> Order:
    """Fixture that creates an order with the requested status."""
    status: OrderStatus = request.param
    return Order(id=1, status=status, items=[], total=Decimal("0"))


@pytest.mark.parametrize(
    "order_in_status",
    [OrderStatus.PENDING, OrderStatus.CONFIRMED, OrderStatus.SHIPPED],
    indirect=True,
    ids=["pending", "confirmed", "shipped"],
)
def test_order_id_present(order_in_status: Order) -> None:
    assert order_in_status.id == 1
```
