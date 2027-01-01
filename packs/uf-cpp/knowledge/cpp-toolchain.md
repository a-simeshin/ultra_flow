---
type: Reference
title: C++ toolchain, tests and CI
topic: cpp-toolchain
version: 4
tags: [cpp, cpp20, build, ci, testing]
---
# C++ toolchain, tests and CI

Use the same preset layout as C: base, `ci`, `asan-ubsan` and a separate
`tsan` preset, since `-fsanitize=thread` cannot be combined with
`-fsanitize=address`. Skip clang-tidy in the sanitizer presets. Pin
dependencies through a vcpkg `builtin-baseline` or a Conan lockfile
(Context7: vcpkg versioning, Conan lockfiles).

In cross-compile, DLL or sanitizer presets use `DISCOVERY_MODE PRE_TEST`
so a discovery failure shows up in CTest, not the build (Context7: cmake
GoogleTest).

B11 has no comment directives for C++: `#pragma` and `#include` are
preprocessor lines, not comments. C and C++ share the `CMakeLists.txt`
marker; when both packs are installed, map single-language paths to the
intended pack.
