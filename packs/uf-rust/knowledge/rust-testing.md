---
type: Reference
title: "Rust tests and nextest reports"
topic: rust-testing
version: 1
tags: [rust, rust185, testing]
---
# Rust tests and nextest reports

Keep unit tests close to the code they exercise. Use tests/ for integration
tests that exercise the crate through its public interface. Propagate setup
errors or explain the expected outcome instead of calling `unwrap`.

Synchronize with the event under test. The scanner flags calls named
`sleep` because it cannot resolve Rust paths. Check whether each hit is
`std::thread::sleep` before diagnosing a blocking wait.

For a project using cargo-nextest, propose this section in
`.config/nextest.toml` if the ci profile lacks a JUnit report.

```toml
[profile.ci.junit]
path = "junit.xml"
```

Run `cargo nextest run --workspace --profile ci` and collect
`target/nextest/ci/junit.xml` from the default target directory.
