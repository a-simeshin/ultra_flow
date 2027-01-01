---
type: Reference
title: C toolchain, tests and CI
topic: c-toolchain
version: 4
tags: [c, c17, build, ci, testing]
---
# C toolchain, tests and CI

Commit a `CMakePresets.json` with a base preset that exports the
compilation database, a `ci` preset, an `asan-ubsan` preset and a separate
`tsan` preset: GCC and Clang refuse `-fsanitize=thread` together with
`-fsanitize=address`. Give each sanitizer preset its own binary directory
and skip clang-tidy there to keep it fast.

CMake adds `-DNDEBUG` to the Release, RelWithDebInfo and MinSizeRel flags,
so a test that checks with `assert` passes in those builds without checking
anything. Report failures through the exit code or cmocka. The pack's check
runs CTest with `--no-tests=error` (CMake 3.17) because CTest otherwise
passes when registration selects no tests, and writes JUnit with
`--output-junit`.

C and C++ share the `CMakeLists.txt` marker. When both packs are installed,
map single-language paths to the intended pack. A Meson or Makefile
project overrides the CMake commands for its path.
