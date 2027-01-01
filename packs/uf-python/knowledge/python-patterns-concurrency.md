---
type: Reference
title: "Async Concurrency & FastAPI Performance"
topic: python-patterns-concurrency
version: 4
tags: [python, python312, concurrency]
---
# Async Concurrency & FastAPI Performance

Event loop, `to_thread`, `TaskGroup`, cancellation, lifespan and the AnyIO
thread limiter are in the docs (Context7: fastapi async, anyio threads,
sqlalchemy asyncio). What they do not say:

## Let Ruff find blocking calls

The pack's Ruff set includes the `ASYNC` rules, so a blocking call inside
`async def` fails the lint gate; treat a finding as a bug, not a style nit.
Ruff cannot see a sync database driver or SDK call, so review those by hand.

## The 40-thread pool is shared

Sync `def` endpoints, sync dependencies and `run_in_threadpool` all draw on
the same limiter. A sync endpoint that holds a database connection while it
waits can exhaust the thread pool before the connection pool, and then every
sync request queues. Prefer `async` dependencies; if sync endpoints dominate,
raise `total_tokens` in the lifespan to at least the DB pool size. Trade-off:
each thread costs stack memory and context switches.

## Circuit breakers: pick an asyncio one

pybreaker supports async only for Tornado. Used as a decorator on an
`async def`, it wraps the call that creates the coroutine, so it records
success before the `await` and never opens. Use an asyncio-native breaker
such as purgatory (`AsyncCircuitBreakerFactory`).
