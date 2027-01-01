---
type: Reference
title: Go tests and synchronization
topic: go-testing
version: 1
tags: [go, go126, testing, concurrency]
---
# Go tests and synchronization

Keep `*_test.go` files beside the package they exercise. Put input files
and expected outputs under `testdata/`. Name table cases after the behavior
they demonstrate and report the input, actual result and expected result
on failure.

Wait for an observable event such as a channel receive before checking the
result of a goroutine. A fixed `time.Sleep` can expire before the worker
runs. Bound the wait with a deadline and stop the worker during cleanup.
