---
type: Reference
title: "Testing philosophy"
topic: python-testing-philosophy
version: 1
tags: [python, python312, testing]
---
## Testing philosophy

```
┌────────────────────────────────────────────────────────────────────────┐
│           REAL INTEGRATION TESTS                                       │
│      (HTTP via httpx, Postgres/Kafka via testcontainers)               │
│                                                                        │
│    → Primary suite for common scenarios                                │
│    → Stable feedback during agent development                          │
│    → Catch real bugs (migrations, schemas, serialization)              │
└────────────────────────────────────────────────────────────────────────┘
                            +
┌────────────────────────────────────────────────────────────────────────┐
│           UNIT TESTS WITH PROTOCOL-FAKES / pytest-mock                 │
│              (edge cases, validation branches)                         │
│                                                                        │
│    → Bring coverage up to 80/80 (line + branch)                        │
│    → Edge cases: concurrent updates, retries, partial failures         │
│    → Fast feedback for domain logic                                    │
└────────────────────────────────────────────────────────────────────────┘
                            +
┌────────────────────────────────────────────────────────────────────────┐
│              PROPERTY-BASED TESTS (Hypothesis)                         │
│                                                                        │
│    → Invariants include serialization round trips and idempotence      │
│    → Automatically find minimal counterexamples                        │
│    → One property can catch bugs missed by 50 examples                 │
└────────────────────────────────────────────────────────────────────────┘
```

## Testing guidelines

### 1. Never mock databases, queues or HTTP servers

`testcontainers-python` starts real Postgres/Redis/Kafka in Docker. Mocking a database =
the test passes but production migration fails.

```
Infrastructure (databases, queues, HTTP API) → testcontainers / respx
Internal services (your own classes) → Protocol fake or pytest-mock
Time → freezegun / time-machine
External HTTP APIs (payments, GigaChat, etc.) → respx (httpx) or responses (requests)
```

### 2. Scenario priority

```
┌────────────────────────────────────────────────────────────────────────┐
│  1. POSITIVE SCENARIOS (first!)                                        │
│     → Happy path: valid request → successful response                  │
│     → The main business flow works end-to-end                          │
└────────────────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────────────────┐
│  2. CRITICAL FAILURE CASES                                             │
│     → 404: resource not found                                          │
│     → 422: Pydantic validation errors                                  │
│     → 409: business rule conflict                                      │
│     → 401/403: unauthorized/forbidden                                  │
└────────────────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────────────────┐
│  3. EDGE CASES (unit + property-based)                                 │
│     → Boundary values via Hypothesis                                   │
│     → Concurrent updates, race conditions                              │
│     → Retry/timeout logic                                              │
└────────────────────────────────────────────────────────────────────────┘
```

### 3. What to exclude from tests

```python
# ❌ Avoid performance benchmarks
def test_create_order_performance():
    start = time.perf_counter()
    for _ in range(1000):
        order_service.create(request)
    duration = time.perf_counter() - start
    assert duration < 5.0  # ❌ Flaky! Hardware dependent CI

# ❌ Do not test throughput / latency
async def test_api_handles_100_rps(): ...  # ❌ Use locust/k6 outside pytest

# ❌ Avoid mocking your own business logic
def test_create_order():
    mock_service = Mock()
    mock_service.create.return_value = Mock(id=1)
    result = mock_service.create(Mock())  # ❌ Testing a mock of a mock
    assert result.id == 1  # ❌ Meaningless

# ✅ Test functionality
async def test_create_order_with_valid_request_returns_201(client):
    request = build_valid_order_request()

    response = await client.post("/api/orders", json=request)

    assert response.status_code == 201
    assert response.json()["total"] == "300.00"
```
