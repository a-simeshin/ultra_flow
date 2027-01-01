---
type: Reference
title: "Integration Tests"
topic: python-testing-integration
version: 1
tags: [python, python312, testing, integration]
---
# Part 5: Integration Tests

## 18. testcontainers-python: real dependencies

```python
# BAD: SQLite instead of Postgres misses PostgreSQL-specific bugs
@pytest.fixture(scope="session")
def db():
    return create_engine("sqlite:///:memory:")  # No JSON, ARRAY or GIN indexes


# GOOD: Real Postgres via testcontainers
import pytest
from testcontainers.postgres import PostgresContainer
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine


@pytest.fixture(scope="session")
def postgres_container() -> Iterator[PostgresContainer]:
    """PostgreSQL container per session (about three seconds to start)."""
    with PostgresContainer("postgres:16-alpine", driver="psycopg") as container:
        yield container


@pytest.fixture(scope="session")
async def async_engine(postgres_container: PostgresContainer) -> AsyncIterator[AsyncEngine]:
    """Async engine, create the schema once."""
    url = postgres_container.get_connection_url(driver="asyncpg")
    engine = create_async_engine(url, pool_pre_ping=True)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()


@pytest.fixture
async def db_session(async_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Roll back each session for isolation via savepoint."""
    async with async_engine.connect() as connection:
        await connection.begin()
        async with AsyncSession(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        ) as session:
            yield session
        await connection.rollback()
```

**Other containers:**
```python
from testcontainers.redis import RedisContainer
from testcontainers.kafka import KafkaContainer
from testcontainers.minio import MinioContainer
from testcontainers.localstack import LocalStackContainer  # AWS

@pytest.fixture(scope="session")
def redis_container():
    with RedisContainer("redis:7-alpine") as container:
        yield container

@pytest.fixture(scope="session")
def kafka_container():
    with KafkaContainer("confluentinc/cp-kafka:7.5.0") as container:
        yield container
```

## 19. httpx AsyncClient: FastAPI in-process

`httpx.AsyncClient` via `ASGITransport` without requests or an external server.

```python
# BAD: requests + running server
import requests

def test_get_user():
    resp = requests.get("http://localhost:8000/users/1")  # ❌ requires a server
    assert resp.status_code == 200


# GOOD: httpx AsyncClient: in-process
import pytest
from httpx import ASGITransport, AsyncClient
from collections.abc import AsyncIterator

from myservice.api import create_app


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """HTTP-client calls FastAPI directly without a network stack."""
    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


async def test_get_user_returns_user_data(client: AsyncClient, populated_db) -> None:
    """User lookup returns correct fields."""
    response = await client.get("/users/1")

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["email"] == "user1@test.com"


async def test_create_user_returns_201(client: AsyncClient) -> None:
    """User creation returns 201."""
    payload = {"name": "Ivan", "email": "ivan@test.com"}

    response = await client.post("/users", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Ivan"
    assert data["email"] == "ivan@test.com"
    assert "id" in data
```

## 20. HTTP Integration Tests

```python
class TestOrdersAPI:
    """Tests for /api/orders."""

    class TestCreateOrder:
        """POST /api/orders."""

        async def test_with_valid_request_returns_201_and_order(
            self, client: AsyncClient
        ) -> None:
            """Valid request creates an order with status 201 and the expected body."""
            request = {
                "customer_id": 1,
                "items": [
                    {"product_id": 1, "quantity": 2, "price": "100.00"},
                    {"product_id": 2, "quantity": 1, "price": "200.00"},
                ],
            }

            response = await client.post("/api/orders", json=request)

            assert response.status_code == 201
            data = response.json()
            assert data["id"] > 0
            assert Decimal(data["total"]) == Decimal("400.00")
            assert data["status"] == "pending"

        async def test_with_empty_items_returns_422(self, client: AsyncClient) -> None:
            """Empty list items: 422 Unprocessable Entity."""
            request = {"customer_id": 1, "items": []}

            response = await client.post("/api/orders", json=request)

            assert response.status_code == 422
            error = response.json()
            assert any("items" in err["loc"] for err in error["detail"])

        async def test_persisted_in_db(
            self, client: AsyncClient, db_session: AsyncSession
        ) -> None:
            """Order visible in database after POST."""
            response = await client.post("/api/orders", json=build_valid_request())
            order_id = response.json()["id"]

            from_db = await db_session.get(OrderModel, order_id)

            assert from_db is not None
            assert from_db.id == order_id

    class TestGetOrder:
        """GET /api/orders/{id}."""

        async def test_existing_order_returns_200(
            self, client: AsyncClient, existing_order: Order
        ) -> None:
            response = await client.get(f"/api/orders/{existing_order.id}")

            assert response.status_code == 200
            assert response.json()["id"] == existing_order.id

        async def test_missing_order_returns_404(self, client: AsyncClient) -> None:
            response = await client.get("/api/orders/999999")

            assert response.status_code == 404
            assert response.json()["code"] == "NOT_FOUND"
```

## 21. respx: mocking external HTTP API

For external APIs (payments, GigaChat, etc.), use `respx` for httpx and `responses` for requests.

```python
# BAD: real payment calls in tests are flaky, slow and potentially expensive
async def test_process_payment(client):
    response = await client.post("/api/orders/1/pay")  # ❌ real request!


# GOOD: respx for httpx
import respx
from httpx import Response

@respx.mock
async def test_process_payment_when_gateway_returns_success(
    client: AsyncClient, existing_order: Order
) -> None:
    """Successful gateway payment."""
    payment_route = respx.post("https://gateway.example.com/api/payments").mock(
        return_value=Response(
            200,
            json={"transaction_id": "txn-123", "status": "SUCCESS"},
        )
    )

    response = await client.post(f"/api/orders/{existing_order.id}/pay")

    assert response.status_code == 200
    assert response.json()["status"] == "paid"

    # check that the request body was correct
    assert payment_route.called
    request = payment_route.calls.last.request
    assert json.loads(request.content)["amount"] == "300.00"


@respx.mock
async def test_process_payment_when_gateway_fails_returns_502(
    client: AsyncClient, existing_order: Order
) -> None:
    """Payment gateway error: 502 Bad Gateway."""
    respx.post("https://gateway.example.com/api/payments").mock(
        return_value=Response(500, text="Internal Server Error")
    )

    response = await client.post(f"/api/orders/{existing_order.id}/pay")

    assert response.status_code == 502


@respx.mock
async def test_process_payment_when_gateway_timeout_returns_504(
    client: AsyncClient, existing_order: Order
) -> None:
    """Payment gateway timeout: 504 Gateway Timeout."""
    import httpx
    respx.post("https://gateway.example.com/api/payments").mock(
        side_effect=httpx.TimeoutException("timeout")
    )

    response = await client.post(f"/api/orders/{existing_order.id}/pay")

    assert response.status_code == 504
```

## 22. Database Integration Tests

```python
class TestOrderRepository:
    """OrderRepository integration with real Postgres."""

    async def test_save_and_find_by_id(self, db_session: AsyncSession) -> None:
        """Save and retrieve by ID."""
        repo = OrderRepository(db_session)
        order = build_order(customer_id=1)

        saved = await repo.save(order)

        found = await repo.find_by_id(saved.id)
        assert found is not None
        assert found.id == saved.id

    async def test_find_by_status_returns_only_matching(
        self, db_session: AsyncSession
    ) -> None:
        """Status filter returns only matches."""
        repo = OrderRepository(db_session)
        await repo.save(build_order(status=OrderStatus.PENDING))
        await repo.save(build_order(status=OrderStatus.PENDING))
        await repo.save(build_order(status=OrderStatus.SHIPPED))

        pending = await repo.find_by_status(OrderStatus.PENDING)

        assert len(pending) == 2
        assert all(o.status == OrderStatus.PENDING for o in pending)

    async def test_calculate_total_by_customer(self, db_session: AsyncSession) -> None:
        """Aggregate by customer."""
        repo = OrderRepository(db_session)
        await repo.save(build_order(customer_id=1, total=Decimal("100")))
        await repo.save(build_order(customer_id=1, total=Decimal("200")))
        await repo.save(build_order(customer_id=2, total=Decimal("500")))

        total = await repo.calculate_total_by_customer(customer_id=1)

        assert total == Decimal("300")
```
