---
type: Reference
title: "Async Tests"
topic: python-testing-async
version: 2
tags: [python, python312, testing, concurrency]
---
# Async Tests

## One runner per project

Use pytest-asyncio in auto mode for services on asyncio (FastAPI, SQLAlchemy
async, asyncpg). The fixtures and integration pages of this pack assume it.
Switch to the AnyIO pytest plugin only when the code must also run on Trio.
Never enable both: the AnyIO docs state that its auto mode does not work
while pytest-asyncio runs in its own auto mode.

## Match the loop scope of shared resources

An async engine, pool or client is bound to the event loop that created it.
pytest-asyncio 1.x gives every test its own loop by default, so a
session-scoped engine used from a test fails with "attached to a different
loop" or hangs on the first query. Pick one loop for the session:

```toml
[tool.pytest]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "session"
asyncio_default_test_loop_scope = "session"
```

Trade-off: tests share one loop, so a test that leaks a task or leaves a
connection checked out can disturb the next one. Data isolation still comes
from the per-test transaction rollback in the fixtures page. If you need a
fresh loop per test, create the engine per test with `NullPool` and accept a
slower suite.

## Run the lifespan when the app needs it

`ASGITransport` does not send lifespan events. If startup opens pools or
loads config, wrap the client in `asgi_lifespan.LifespanManager` and pass
`manager.app` to the transport, otherwise tests pass against an app that
never started.

## Test concurrency with a TaskGroup

Concurrent requests catch shared mutable state in handlers and dependencies
that sequential tests never hit:

```python
async def test_concurrent_requests(client: AsyncClient) -> None:
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(client.get(f"/users/{uid}")) for uid in range(1, 6)]
    assert [t.result().status_code for t in tasks] == [200] * 5
```
