---
type: Reference
title: C++ toolchain and CI
topic: cpp-toolchain
version: 2
tags: [cpp, cpp20, build, ci]
---
# C++ toolchain and CI

Commit a `CMakePresets.json` and make CI call presets by name instead of
spelling out configure flags. Developers and CI then build the same
configuration. Keep personal overrides in the uncommitted
`CMakeUserPresets.json`. A useful default set is a base preset that exports
the compilation database, a `ci` preset, an `asan-ubsan` preset and a
separate `tsan` preset, since ThreadSanitizer cannot share a build with
AddressSanitizer. Workflow presets need CMake 3.25.

Pin third-party dependencies through a lockable manager: a vcpkg manifest
with a `builtin-baseline`, or a Conan lockfile. Without a pinned baseline
two machines resolve different versions and a green CI run proves nothing
about the next one. Look up dependency APIs in Context7 at the pinned
versions.

Keep sanitizer builds in their own binary directory. Run clang-tidy against
the exported compilation database so it sees the real flags, and skip it in
sanitizer presets to keep them fast. C and C++ share the `CMakeLists.txt`
marker; when both packs are installed, map single-language paths to the
intended pack.
