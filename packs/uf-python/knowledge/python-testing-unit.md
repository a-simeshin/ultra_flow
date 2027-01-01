---
type: Reference
title: "Unit Tests with Mocks"
topic: python-testing-unit
version: 1
tags: [python, python312, testing, mocking]
---
# Part 6: Unit Tests with Mocks

## 23. pytest-mock: mocker fixture

`pytest-mock` provides the `mocker` fixture with automatic cleanup. Prefer it to direct `unittest.mock` use.

```python
# BAD: unittest.mock with manual management
from unittest.mock import patch

def test_send_notification():
    with patch("myservice.services.email.send") as mock_send:
        notification_service.notify_user(user)
        mock_send.assert_called_once()


# GOOD: pytest-mock: auto-cleanup, cleaner
def test_send_notification(mocker: MockerFixture) -> None:
    mock_send = mocker.patch("myservice.services.email.send")

    notification_service.notify_user(user)

    mock_send.assert_called_once()
```

## 24. autospec: required

`Mock(spec=Class)` or `mocker.create_autospec(Class)` to catch signature changes.

```python
# BAD: plain Mock keeps the test "green"
def test_create_order():
    repo = Mock()
    repo.save_order_lol_typo.return_value = order  # ❌ Mock accepts any name!
    service = OrderService(repo)
    service.create(request)
    repo.save_order_lol_typo.assert_called()  # ❌ passes but fails in production


# GOOD: autospec: Mock checks that the method exists
def test_create_order(mocker: MockerFixture) -> None:
    repo = mocker.create_autospec(OrderRepository, spec_set=True)
    repo.save.return_value = order

    service = OrderService(repo)
    service.create(request)

    repo.save.assert_called_once()
    repo.save_order_lol_typo  # ❌ AttributeError: method does not exist
```

## 25. Protocol-based fakes: over mocks

A small Protocol fake can be simpler than configuring Mock.

```python
# Protocol defines the contract
class OrderRepository(Protocol):
    async def save(self, order: Order) -> Order: ...
    async def find_by_id(self, order_id: int) -> Order | None: ...
    async def find_by_status(self, status: OrderStatus) -> list[Order]: ...


# Simple in-memory fake
class FakeOrderRepository:
    """In-memory fake for tests is clearer than mocks."""

    def __init__(self) -> None:
        self._storage: dict[int, Order] = {}
        self._next_id = 1

    async def save(self, order: Order) -> Order:
        if order.id == 0:
            order = replace(order, id=self._next_id)
            self._next_id += 1
        self._storage[order.id] = order
        return order

    async def find_by_id(self, order_id: int) -> Order | None:
        return self._storage.get(order_id)

    async def find_by_status(self, status: OrderStatus) -> list[Order]:
        return [o for o in self._storage.values() if o.status == status]


# A test with a fake reads like ordinary code
async def test_create_order_persists_with_pending_status() -> None:
    repo = FakeOrderRepository()
    service = OrderService(repo=repo)

    result = await service.create(build_request())

    assert result.id > 0
    assert result.status == OrderStatus.PENDING
    assert (await repo.find_by_id(result.id)) == result
```

**Choosing between a fake and mock:**
- **Fake**: for simple dependencies with 2-5 methods (CRUD).
- **Mock**: when you must verify *exactly how* a call was made to (assert_called_with).

## 26. Edge Cases: a use case for mock

```python
class TestEdgeCases:
    """Edge cases to reach target coverage."""

    async def test_cancel_when_concurrent_update_retries_and_succeeds(
        self, mocker: MockerFixture
    ) -> None:
        """Concurrent update: retry, then succeed on the second attempt."""
        repo = mocker.create_autospec(OrderRepository, spec_set=True)
        order = build_order(status=OrderStatus.PENDING)
        repo.find_by_id.return_value = order
        repo.save.side_effect = [
            OptimisticLockError("Concurrent update"),
            replace(order, status=OrderStatus.CANCELLED),
        ]

        service = OrderService(repo=repo)
        result = await service.cancel(order.id)

        assert result.status == OrderStatus.CANCELLED
        assert repo.save.call_count == 2

    async def test_create_order_when_notification_fails_still_saves_order(
        self, mocker: MockerFixture
    ) -> None:
        """Notification failure leaves order creation intact."""
        repo = FakeOrderRepository()
        notifier = mocker.create_autospec(NotificationService, spec_set=True)
        notifier.send_order_created.side_effect = NotifierError("email service down")

        service = OrderService(repo=repo, notifier=notifier)
        result = await service.create(build_request())

        assert result is not None  # order saved despite failure notifier
        assert (await repo.find_by_id(result.id)) is not None

    async def test_partial_payment_updates_remaining_amount(
        self, mocker: MockerFixture
    ) -> None:
        """Partial payment updates remaining_amount."""
        repo = FakeOrderRepository()
        order = await repo.save(build_order(total=Decimal("1000")))
        gateway = mocker.create_autospec(PaymentGateway, spec_set=True)
        gateway.charge.return_value = PaymentResult(
            charged=Decimal("500"),
            status=PaymentStatus.PARTIAL,
        )

        service = OrderService(repo=repo, gateway=gateway)
        await service.process_payment(order.id)

        updated = await repo.find_by_id(order.id)
        assert updated.remaining_amount == Decimal("500")
```

## 27. freezegun: freeze time

```python
from freezegun import freeze_time

@freeze_time("2026-01-15 10:00:00")
def test_create_order_sets_created_at_to_now():
    """created_at = current time."""
    order = order_service.create(request)
    assert order.created_at == datetime(2026, 1, 15, 10, 0, 0)


def test_token_expires_after_one_hour():
    """JWT token expires in one hour."""
    with freeze_time("2026-01-15 10:00:00"):
        token = auth_service.create_token(user_id=1)

    with freeze_time("2026-01-15 11:00:01"):
        with pytest.raises(TokenExpiredError):
            auth_service.verify(token)


# Advance time within a test
def test_billing_cycle():
    with freeze_time("2026-01-01") as frozen:
        subscription = create_subscription(user_id=1)

        frozen.tick(timedelta(days=30))  # +30 days
        billing_service.process_renewal(subscription.id)

        assert subscription.next_billing == datetime(2026, 3, 2)
```

⚠️ Alternatively, `time-machine` is faster on large projects with the same API.
