---
type: Reference
title: "Rust tests and nextest reports"
topic: rust-testing
version: 3
tags: [rust, rust185, testing]
---
# Rust tests and nextest reports

Prefer `expect` with a message over `?` in tests: a panic reports the file
and line, while a `Result` test reports only the error value. Keep `unwrap`
out of production with `clippy::unwrap_used` plus `allow-unwrap-in-tests`
instead of banning it everywhere.

The pack runs nextest with `--profile ci`; give that profile a JUnit path
under `[profile.ci.junit]` in `.config/nextest.toml` if it lacks one. The
sleep scanner sees only the final call name, so check that a `sleep` hit is
`std::thread::sleep` before calling it a blocking wait.
