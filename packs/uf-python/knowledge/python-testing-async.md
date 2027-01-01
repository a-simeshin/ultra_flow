---
type: Reference
title: "Async Tests"
topic: python-testing-async
version: 1
tags: [python, python312, testing, concurrency]
---
# Part 9: Async Tests

## 33. pytest-asyncio with asyncio_mode="auto"

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"  # all async tests run automatically
```

```python
# With asyncio_mode = "auto", omit decorators
async def test_fetch_user_returns_user(db_session: AsyncSession) -> None:
    """Get a user from the database."""
    repo = UserRepository(db_session)
    await repo.save(User(name="Ivan", email="ivan@test.com"))

    user = await repo.find_by_email("ivan@test.com")

    assert user is not None
    assert user.name == "Ivan"
```

## 34. Concurrent scenarios: TaskGroup

```python
async def test_concurrent_requests_handled_correctly(client: AsyncClient) -> None:
    """API handles five concurrent requests correctly."""
    async with asyncio.TaskGroup() as tg:
        tasks = [
            tg.create_task(client.get(f"/users/{uid}"))
            for uid in range(1, 6)
        ]

    statuses = [t.result().status_code for t in tasks]
    assert all(s == 200 for s in statuses)
```

## 35. anyio for backend-independent tests

```python
# For code using AnyIO (FastAPI, asyncpg), test with anyio
@pytest.mark.anyio
async def test_works_on_both_asyncio_and_trio():
    """Test runs on both asyncio and Trio backends."""
    result = await my_anyio_function()
    assert result == "ok"


@pytest.fixture
def anyio_backend():
    return "asyncio"
```
