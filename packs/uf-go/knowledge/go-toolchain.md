---
type: Reference
title: Go toolchain and CI
topic: go-toolchain
version: 1
tags: [go, go126, build, ci]
---
# Go toolchain and CI

Use the project's pinned tool versions. Check the Go directive in `go.mod`
and look up dependency APIs in Context7 at the resolved versions.

Format changed Go files with `gofmt`. Run `go vet` for suspicious constructs,
`staticcheck` for deeper analysis and `golangci-lint run` for the team's
lint policy. Inspect the active configuration for duplicate checks before
proposing changes. Run `govulncheck` from the module root and review the
reported call paths.

Use `gotestsum --junitfile junit.xml` for CI evidence. The fast check stops
on failure. The full check disables test result caching. If a tool is
missing, propose the project's equivalent or an approved installation and
verify the result on both fixtures.
