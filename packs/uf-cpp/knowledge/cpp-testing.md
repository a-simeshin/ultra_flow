---
type: Reference
title: C++ tests and synchronization
topic: cpp-testing
version: 2
tags: [cpp, cpp20, testing]
---
# C++ tests and synchronization

Default to GoogleTest or Catch2, whichever the project already uses, and
register tests with `gtest_discover_tests` or `catch_discover_tests`. Both
list the test cases from the built binary, so each case is its own CTest
entry with its own result and timeout, and new tests need no CMake rerun.
The cost is that discovery runs the binary at build time, so a
cross-compiled build needs an emulator or falls back to source scanning.

Synchronize threaded tests on an event, not on time: `std::latch`, a
`std::condition_variable::wait_for` with a deadline, or `future::wait_for`.
A fixed `sleep_for` passes on a fast machine and flakes in CI. Prefer
`std::jthread` so workers join on every exit path, including a failed
assertion that returns early.

Run the suite in an AddressSanitizer plus UndefinedBehaviorSanitizer preset,
and threaded code in a separate ThreadSanitizer preset: data races and
lifetime bugs rarely fail a normal run.
