---
type: Reference
title: "Rust tests and nextest reports"
topic: rust-testing
version: 2
tags: [rust, rust185, testing]
---
# Rust tests and nextest reports

Keep unit tests in a `#[cfg(test)]` module beside the code and use `tests/`
for integration tests through the public interface only.

Use `unwrap` and `expect` freely in tests. A panic is how a Rust test fails,
and it reports the exact file and line; prefer `expect` with a message that
says what should have held. A test returning `Result` with `?` is shorter
but reports only the error value, not the line that failed, unless the
error type captures its location with `#[track_caller]`. To keep `unwrap`
out of production code, enable `clippy::unwrap_used` with
`allow-unwrap-in-tests` rather than banning it everywhere.

For CI evidence with cargo-nextest, give the `ci` profile a JUnit path in
`.config/nextest.toml` if it lacks one. The sleep scanner sees only the
final call name, so check that a `sleep` hit is `std::thread::sleep` before
calling it a blocking wait.
