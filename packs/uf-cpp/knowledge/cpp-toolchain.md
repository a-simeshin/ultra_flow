---
type: Reference
title: C++ toolchain and CI
topic: cpp-toolchain
version: 1
tags: [cpp, cpp20, build, ci]
---
# C++ toolchain and CI

Use the project's pinned tools and look up dependency APIs in Context7 at
the resolved versions. C and C++ share the `CMakeLists.txt` marker. When
both packs are installed, map single-language paths to the intended pack.

Use CMake 3.21 or later with Ninja or Makefiles. Configure with
`cmake -S . -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON` before analysis.
Build the targets, then run CTest with `--output-junit junit.xml` in the
build tree. The fast check stops at the first failure. Both checks reject
an empty test suite.

Format changed files with clang-format. Review `.clang-format` and
`.clang-tidy` before proposing policy changes. Run clang-tidy and Cppcheck
against the compilation database. Use a separate `build-sanitized` tree
for AddressSanitizer and UndefinedBehaviorSanitizer with a compatible
compiler and runtime. If a tool is unavailable, propose a project provider
and verify it against both fixtures.
