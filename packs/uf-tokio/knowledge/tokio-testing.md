---
type: Reference
title: "Tokio tests and async traps"
topic: tokio-testing
version: 3
tags: [rust, tokio, tokio1, testing, concurrency]
---
# Tokio tests and async traps

Use `start_paused = true` only for tests without real I/O. While a real
socket or file read is pending the runtime is idle, the paused clock jumps
to the next timer, and a `timeout` around real I/O fires early (tokio issue
8232, still reported on 1.50 and later). Tests with real sockets run on the
real clock.

Clippy's `await_holding_lock` is only a warning (suspicious group); deny it
in CI so a `std::sync` guard held across `.await` fails the build.

Do not hold a sqlx transaction open across a reqwest call. The transaction
pins a pool connection for the whole HTTP wait, and a burst the size of the
pool exhausts it with `PoolTimedOut` in unrelated handlers. Commit, call,
then open a new transaction.
