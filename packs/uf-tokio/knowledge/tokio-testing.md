---
type: Reference
title: "Deterministic Tokio tests"
topic: tokio-testing
version: 1
tags: [rust, tokio, tokio1, testing, concurrency]
---
# Deterministic Tokio tests

Wait for a readiness signal before sending requests. For time-dependent
behavior, advance a controlled clock when the project's features support it.
A call to `std::thread::sleep` blocks the runtime thread and can prevent
the task under test from making progress.

Limit a synchronous lock guard to a lexical scope that ends before the next
await point. Exercise the contention path and check that all spawned tasks
finish or shut down before the test releases its resources.
