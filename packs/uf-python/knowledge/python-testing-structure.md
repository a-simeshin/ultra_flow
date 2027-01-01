---
type: Reference
title: "Basic patterns"
topic: python-testing-structure
version: 1
tags: [python, python312, testing]
---
# Part 1: Basic patterns

## 1. Naming Convention

Format is `test_<unit>_<scenario>_<expected>`. Use English names. Russian is acceptable for docstring.

```python
# Format: test_method_condition_expectedResult
def test_create_order_with_valid_items_returns_order_with_correct_total(): ...

def test_create_order_with_empty_items_raises_validation_error(): ...

def test_find_by_id_when_order_not_found_raises_not_found_error(): ...

def test_cancel_when_already_shipped_raises_conflict_error(): ...
```

**Files:**
- Mirror `src/` in tests. Use `tests/unit/services/test_order_service.py` for `src/myservice/services/order_service.py`.
- `*_test.py` or `test_*.py` (pytest auto-discovery).

## 2. Arrange-Act-Assert Structure

AAA separate blocks with blank lines. Let structure replace `# arrange` comments.

```python
# BAD: A wall of code obscures test phases
def test_create_order():
    customer_id = 1
    items = [OrderItem(product_id=1, quantity=2, price=Decimal("100"))]
    request = OrderCreate(customer_id=customer_id, items=items)
    result = order_service.create(request)
    assert result.id > 0
    assert result.total == Decimal("200")


# GOOD: Clear AAA blocks
def test_create_order_with_valid_items_calculates_correct_total():
    """Creating an order calculates the correct total."""
    # Arrange
    request = OrderCreate(
        customer_id=1,
        items=[OrderItem(product_id=1, quantity=2, price=Decimal("100"))],
    )

    # Act
    result = order_service.create(request)

    # Assert
    assert result.id > 0
    assert result.total == Decimal("200")
```

**Alternatively, use given/when/then via docstring:**
```python
def test_cancel_shipped_order_raises_conflict():
    """
    Given: order with status SHIPPED
    When: attempt cancellation
    Then: raises ConflictError
    """
    order = build_order(status=OrderStatus.SHIPPED)

    with pytest.raises(ConflictError, match="shipped"):
        order_service.cancel(order.id)
```

## 3. pytest assertions with introspection

Plain `assert`. pytest shows failure details automatically. Avoid `assertEqual`.

```python
# BAD: unittest-style
self.assertEqual(result.total, Decimal("300"))
self.assertIn("error", response.text)
self.assertTrue(order.is_valid())


# GOOD: pytest plain assert + introspection
assert result.total == Decimal("300")
assert "error" in response.text
assert order.is_valid()


# Check collections
assert len(orders) == 3
assert all(o.status == OrderStatus.PENDING for o in orders)
assert orders[0].id == 1


# Check object fields with separate assertions instead of chaining
assert result is not None
assert result.id > 0
assert result.status == OrderStatus.PENDING


# Check the entire structure with ==
assert result.model_dump() == {
    "id": 1,
    "status": "pending",
    "total": "300.00",
    "items_count": 2,
}
```

**Assertion messages:**
```python
# Add context to complex checks
assert result.id > 0, f"Invalid order ID: {result.id}"
assert response.status_code == 201, (
    f"Expected 201, got {response.status_code}. Body: {response.text}"
)
```

## 4. pytest.raises: check exceptions

```python
# Check the exception type
def test_withdraw_negative_amount_raises():
    with pytest.raises(ValidationError):
        account.withdraw(Decimal("-100"))


# Check type and message via regex
def test_withdraw_negative_amount_raises_with_message():
    with pytest.raises(ValidationError, match=r"must be positive"):
        account.withdraw(Decimal("-100"))


# Access the exception to check attributes
def test_not_found_error_has_entity_info():
    with pytest.raises(NotFoundError) as exc_info:
        order_service.find_by_id(999)

    assert exc_info.value.entity == "Order"
    assert exc_info.value.entity_id == 999
    assert exc_info.value.code == "NOT_FOUND"


# ExceptionGroup: Python 3.11+
def test_validate_order_collects_all_errors():
    with pytest.raises(ExceptionGroup) as exc_info:
        validate_order(invalid_order)

    errors = exc_info.value.exceptions
    assert len(errors) == 3
    assert all(isinstance(e, ValidationError) for e in errors)
```

## 5. pytest.approx: floating-point numbers

```python
# BAD: float equality: flaky
assert result == 0.1 + 0.2  # ❌ 0.30000000000000004 != 0.3


# GOOD: pytest.approx
def test_calculate_discount():
    result = calculate_discount(price=99.99, percent=15)
    assert result == pytest.approx(84.99, abs=0.01)


# For collections
assert results == pytest.approx([1.1, 2.2, 3.3], rel=1e-3)


# Compare Decimal values exactly without approx
assert order.total == Decimal("84.99")
```

## 6. Grouping by class

Group tests for a method or endpoint in one class, like `@Nested` in Java.

```python
class TestOrderService:
    """Tests for OrderService."""

    class TestCreate:
        """create(): order creation."""

        def test_with_valid_items_returns_order(self, order_service: OrderService) -> None:
            """Valid data returns an order."""
            request = build_valid_order_request()

            result = order_service.create(request)

            assert result.id > 0
            assert result.status == OrderStatus.PENDING

        def test_with_empty_items_raises_validation_error(
            self, order_service: OrderService
        ) -> None:
            """Empty item list raises ValidationError."""
            request = OrderCreate(customer_id=1, items=[])

            with pytest.raises(ValidationError, match="items"):
                order_service.create(request)

    class TestCancel:
        """cancel(): order cancellation."""

        def test_pending_order_cancels_successfully(
            self, order_service: OrderService, pending_order: Order
        ) -> None:
            """Pending order can be cancelled."""
            cancelled = order_service.cancel(pending_order.id)

            assert cancelled.status == OrderStatus.CANCELLED

        def test_shipped_order_raises_conflict(
            self, order_service: OrderService, shipped_order: Order
        ) -> None:
            """Cannot cancel a shipped order."""
            with pytest.raises(ConflictError, match="shipped"):
                order_service.cancel(shipped_order.id)
```

⚠️ Pytest classes **must omit** `__init__`. Pass fixtures as method arguments.
