---
type: Reference
title: Go tests and synchronization
topic: go-testing
version: 2
tags: [go, go126, testing, concurrency]
---
# Go tests and synchronization

Keep `*_test.go` files beside the package and fixtures under `testdata/`.
Name table cases after the behavior they show, and make each failure
message carry the input, the value got and the value wanted, in that order,
so the failure reads without opening the test.

Test goroutine and timer code inside `synctest.Test`, generally available
since Go 1.25. Inside the bubble time is fake and advances only when every
goroutine is blocked, and `synctest.Wait` returns once they are, so a test
of a timeout or a retry loop runs instantly and never flakes. Keep real
deadlines only for code that leaves the bubble, such as real network I/O or
child processes, which synctest cannot control.

Pass `t.Context()` to code under test so its goroutines stop when the test
ends, before cleanup functions run. Stop and wait for every worker the test
starts; a leaked goroutine hides the next test's failure.
