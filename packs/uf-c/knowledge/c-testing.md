---
type: Reference
title: C tests and synchronization
topic: c-testing
version: 2
tags: [c, c17, testing]
---
# C tests and synchronization

Register each test executable with CTest and keep the harness small: plain
executables that return nonzero on failure, or cmocka when the code needs
mocks and fixtures. Plain executables have no dependency and work anywhere
CTest runs; cmocka adds mocking and xUnit output for the cost of one
library. Report failures through the exit code, not `assert`, because a
release build with `NDEBUG` turns every `assert` into a passing test.

Run the whole suite again in an AddressSanitizer plus UndefinedBehaviorSanitizer
build. Most C defects (overflows, use after free, signed overflow) do not
fail a normal test run and only show up under the sanitizers. Threaded code
needs a separate ThreadSanitizer run, since TSan cannot be combined with
ASan and costs roughly 5 to 15 times the run time.

Make CTest fail when it selects no tests, so a broken registration cannot
pass as green. In threaded tests wait on a condition with a deadline
(`pthread_cond_timedwait`) instead of a fixed `usleep`, and join every
worker on both the success and the failure path.
