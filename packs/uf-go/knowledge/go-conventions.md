---
type: Reference
title: Go package conventions
topic: go-conventions
version: 1
tags: [go, go126, code, build]
---
# Go package conventions

Run checks from the directory containing `go.mod`. In a repository with
several modules, check each affected module. Commit changes to `go.sum`
with the dependency change that produced them. It records checksums, while
`go.mod` declares requirements.

Keep interfaces small and define them in the consuming package. Return
errors to the caller with enough context to identify the failed operation.
Keep generated files reproducible by changing the generator or its input.

## B11 and tooling

Preserve `//go:build`, `//go:generate`, `//go:embed`, `//nolint` and the
`// Code generated ... DO NOT EDIT.` header. Keep lint exclusions narrow.
If golangci-lint enables revive's `exported` rule, its documentation
requirement can conflict with B11. Flag the conflict for the team before
changing either policy.
