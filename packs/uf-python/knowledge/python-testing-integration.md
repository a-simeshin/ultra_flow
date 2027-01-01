---
type: Reference
title: "Integration Tests"
topic: python-testing-integration
version: 3
tags: [python, python312, testing, integration, concurrency]
---
# Integration Tests

Fixture, testcontainers and httpx APIs are in their docs (Context7:
testcontainers-python, httpx ASGITransport, sqlalchemy "joining a session
into an external transaction", fastapi async tests for `LifespanManager`).

## Real dependencies are the primary suite

Run HTTP tests in-process through `ASGITransport` against the same database
engine as production (Postgres in a testcontainer, one per session), not
SQLite: SQLite passes tests that Postgres types, constraints, JSON and
migrations then fail. Unit tests with fakes cover the branches these tests
cannot reach cheaply.

Isolation default: each test runs in an outer transaction that rolls back
(savepoint mode). It is fast and leaves no data behind, but it cannot test
code that commits on its own connection or reads from another session; for
those tests, clean up with `DELETE`/`TRUNCATE` instead and accept the slower
run.

## pytest-asyncio and shared async resources

An async engine or pool belongs to the loop that created it, and
pytest-asyncio 1.x gives every test its own loop. A session-scoped engine
then fails with "attached to a different loop" or hangs. Set both
`asyncio_default_fixture_loop_scope` and `asyncio_default_test_loop_scope`
to `"session"`; setting only one still mixes loops. Trade-off: a test that
leaks a task or a checked-out connection can disturb the next one. For a
fresh loop per test, build the engine per test with `NullPool` and accept a
slower suite.
