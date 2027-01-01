---
type: Reference
title: Go toolchain, tests and CI
topic: go-toolchain
version: 4
tags: [go, go126, build, ci, testing, concurrency]
---
# Go toolchain, tests and CI

Make golangci-lint v2 the single lint entry point and drop separate
staticcheck or gofmt steps, which repeat its work at other versions. Pin
gotestsum and govulncheck with the `tool` directive, but golangci-lint as a
binary (Context7: golangci-lint install). After a toolchain upgrade run
`go fix` as its own commit (Context7: go fix). The pack's full check passes
`-count=1` so CI never reports a cached pass.

Test timers and goroutines inside `testing/synctest` (Go 1.25) rather than
an injected fake clock library: it needs no clock parameter in production
code, but real network I/O and child processes leave the bubble and keep
real deadlines.

B11: preserve `//go:build`, `//go:generate`, `//go:embed`, `//nolint` and
the `// Code generated ... DO NOT EDIT.` header. revive's `exported` rule
requires doc comments and conflicts with B11; flag it to the team before
changing either policy.
