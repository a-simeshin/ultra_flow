---
type: Reference
title: "Test Data Builders"
topic: python-testing-test-data
version: 1
tags: [python, python312, testing, data]
---
# Part 10: Test Data Builders

## 36. Complete builders

Like Java TestDataBuilders, use a separate reusable module.

```python
# tests/fixtures/builders.py
from decimal import Decimal
from datetime import datetime
from uuid import uuid4

from myservice.domain.order import Order, OrderItem, OrderStatus

# ─────────────────────────────────────────────────────────────
# Orders
# ─────────────────────────────────────────────────────────────

def build_order(
    *,
    id: int = 0,
    customer_id: int = 1,
    status: OrderStatus = OrderStatus.PENDING,
    items: list[OrderItem] | None = None,
    total: Decimal = Decimal("300"),
    created_at: datetime | None = None,
) -> Order:
    """Create a test Order with overridable fields."""
    return Order(
        id=id or 0,
        customer_id=customer_id,
        status=status,
        items=items or [build_order_item()],
        total=total,
        created_at=created_at or datetime(2026, 1, 1, 12, 0),
    )


def build_order_item(
    *,
    product_id: int | None = None,
    quantity: int = 1,
    price: Decimal = Decimal("100"),
) -> OrderItem:
    """Create an OrderItem with defaults."""
    return OrderItem(
        product_id=product_id or hash(uuid4()) % 10000,
        quantity=quantity,
        price=price,
    )


def build_pending_order() -> Order:
    return build_order(status=OrderStatus.PENDING)


def build_shipped_order() -> Order:
    return build_order(status=OrderStatus.SHIPPED)


# ─────────────────────────────────────────────────────────────
# Requests (for API tests)
# ─────────────────────────────────────────────────────────────

def build_valid_order_request() -> dict[str, object]:
    """Valid request body for POST /api/orders."""
    return {
        "customer_id": 1,
        "items": [
            {"product_id": 1, "quantity": 2, "price": "100.00"},
            {"product_id": 2, "quantity": 1, "price": "100.00"},
        ],
    }
```

Usage:
```python
from tests.fixtures.builders import build_order, build_pending_order

async def test_cancel_pending_order(order_service: OrderService, db_session) -> None:
    saved = await db_session.save(build_pending_order())

    result = await order_service.cancel(saved.id)

    assert result.status == OrderStatus.CANCELLED
```

## 37. Faker: realistic data

```python
from faker import Faker

@pytest.fixture(scope="session")
def faker() -> Faker:
    """Faker with a fixed seed for reproducibility."""
    fake = Faker("ru_RU")
    Faker.seed(42)
    return fake


def test_create_user_with_realistic_data(faker: Faker, user_service):
    """Create a user with realistic data."""
    user_data = {
        "email": faker.email(),
        "name": faker.name(),
        "phone": faker.phone_number(),
    }

    user = user_service.create(user_data)

    assert user.email == user_data["email"]
```
