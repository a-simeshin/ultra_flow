---
type: Reference
title: Verify the dependency range of a Dart package
topic: dart-kit
version: 1
tags: [dart, dart3, build, testing]
---
# Verify the dependency range of a Dart package

A library can pass every test with the maintainer's resolution and still
break a consumer that selects an older allowed dependency. Keep the public
surface in the package entry point. Exercise it from tests that import
the package as consumers do. A test that imports only implementation files
can stay green after a public export disappears.

For a published library, run analysis and those tests in two clean jobs,
one with upgraded dependencies and one with downgraded dependencies. If a
new call fails in the second job, raise the minimum for that dependency or
keep the older implementation. The extra resolution costs CI time and tests
only two points in the range. Add a targeted resolution for a reported
consumer conflict. For a deployed application, prioritize reproducing the
reviewed lockfile instead. Check upgrades in a separate change.

Before tagging a library, inspect the publish dry run for missing exported
sources, accidental fixtures and private files. A clean checkout can still
contain ignored files that never reach consumers.

Checked 2027-01-01 against Dart's [dependency guidance](https://dart.dev/tools/pub/dependencies)
and [publication guidance](https://dart.dev/tools/pub/publishing), both updated 2026-12-30.
