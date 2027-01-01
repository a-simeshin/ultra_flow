---
type: Reference
title: C++ tests and synchronization
topic: cpp-testing
version: 1
tags: [cpp, cpp20, testing]
---
# C++ tests and synchronization

Register tests with CTest and keep test sources under `tests/`. Return a
nonzero exit code for a failed expectation even when assertions are disabled.
Cover empty inputs, boundary sizes and the first value outside each range.

Wait for an observable condition with a deadline. A fixed `std::this_thread::sleep_for`
delay can expire before a worker runs. Stop workers and release their
resources on both success and failure.
