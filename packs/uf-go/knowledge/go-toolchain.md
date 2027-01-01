---
type: Reference
title: Go toolchain and CI
topic: go-toolchain
version: 2
tags: [go, go126, build, ci]
---
# Go toolchain and CI

Make golangci-lint v2 the single lint entry point. It already runs `go vet`,
staticcheck (which absorbed gosimple and stylecheck) and the gofmt and
goimports formatters, so separate staticcheck or gofmt steps repeat the same
work and can disagree on versions. If the project keeps a standalone
staticcheck step next to golangci-lint, propose dropping one of them.

Pin Go-based tools such as gotestsum and govulncheck with the `tool`
directive (Go 1.24) and run them with `go tool`, so every machine uses the
versions in `go.mod`. Install golangci-lint as a pinned binary instead: its
maintainers do not support building it through `go tool`, and its
dependencies would mix into the module graph.

After raising the `go` directive, run the Go 1.26 `go fix` modernizers and
review the diff in its own commit. Treat govulncheck findings with a call
stack as real and informational ones as upgrades to schedule. The full test
run disables the result cache so CI never reports a cached pass.
