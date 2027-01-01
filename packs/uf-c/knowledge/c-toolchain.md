---
type: Reference
title: C toolchain and CI
topic: c-toolchain
version: 2
tags: [c, c17, build, ci]
---
# C toolchain and CI

Commit a `CMakePresets.json` and make CI call presets by name instead of
spelling out configure flags. Developers and CI then build the same
configuration, and a new contributor gets the sanitizer build with one
command. Keep personal overrides in the uncommitted `CMakeUserPresets.json`.
A useful default set is a base preset that exports the compilation
database, a `ci` preset, an `asan-ubsan` preset and a separate `tsan`
preset, since ThreadSanitizer cannot share a build with AddressSanitizer.
Workflow presets need CMake 3.25; stay within the schema version the CI
runners support.

Keep sanitizer builds in their own binary directory so instrumented objects
never mix with the release build. Run clang-tidy and Cppcheck against the
exported compilation database, which gives them the real flags and include
paths; skip clang-tidy in the sanitizer presets to keep them fast.

C and C++ share the `CMakeLists.txt` marker. When both packs are installed,
map single-language paths to the intended pack. A Meson or Makefile
project keeps its own commands; override the CMake ones for its path.
