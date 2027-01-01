---
type: Reference
title: Verify the dependency range of a Dart package
topic: dart-kit
version: 2
tags: [dart, dart3, build, testing]
---
# Verify the dependency range of a Dart package

For a published library, run a second CI job after `dart pub downgrade`,
but run only `dart analyze --fatal-infos` there. Analysis is what catches
a call to an API newer than a declared floor; tests at the floor mostly
exercise old dev tooling, and old `test_core` releases allowed by the range
cannot start tests on current Dart. If you do run tests there, raise the
dev-dependency floors instead of pinning around failures. For an
application, reproduce the reviewed lockfile instead.
