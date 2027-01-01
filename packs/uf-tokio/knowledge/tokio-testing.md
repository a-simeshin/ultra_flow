---
type: Reference
title: "Deterministic Tokio tests"
topic: tokio-testing
version: 2
tags: [rust, tokio, tokio1, testing, concurrency]
---
# Deterministic Tokio tests

Test time-dependent code with `#[tokio::test(start_paused = true)]` and the
`test-util` feature in dev-dependencies. With the clock paused, the runtime
jumps to the next timer whenever it has nothing else to do, so a 30 second
timeout test finishes instantly and never flakes. Measure with
`tokio::time::Instant`, not `std::time::Instant`, which keeps real time.
Paused time needs the current-thread runtime, and a running
`spawn_blocking` task stops the auto-advance, so a test mixing real I/O
and timers may hang instead of failing; wrap its waits in
`tokio::time::timeout`.

Never call `std::thread::sleep` in async code: it blocks the runtime thread
and the task under test cannot progress. Drop a `std::sync` lock guard
before the next `.await`; Clippy's `await_holding_lock` catches the
violation, so keep it enabled in CI. Wait for a readiness signal before
sending requests, and check that spawned tasks finish before the test ends.
