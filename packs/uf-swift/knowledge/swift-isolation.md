---
type: Reference
title: "Choosing isolation for a Swift feature"
topic: swift-isolation
version: 3
tags: [swift, swift62, code, testing]
---
# Choosing isolation for a Swift feature

**Defaults differ by target.** New Xcode 26 app projects isolate code to
the main actor by default and enable Approachable Concurrency. A SwiftPM
target stays `nonisolated` unless its `swiftSettings` set
`.defaultIsolation(MainActor.self)`. Code moved from the app into a
package therefore changes isolation and can gain or lose diagnostics;
check both targets' settings before moving it. Some senior Swift
developers still prefer a nonisolated default for libraries.

**Async is not off the actor.** Under Approachable Concurrency a
nonisolated async function runs on the caller's actor (Context7: swift
6.2 concurrent); add `@concurrent` only when a trace shows it stalls frames.

**JUnit gate.** `swift test --xunit-output junit.xml` writes Swift Testing
results to a sibling `junit-swift-testing.xml`; `junit.xml` holds only
XCTest, and only with `--parallel`. A package with only `@Test` cases
never creates `junit.xml`. Point uf's `check.junit` at `junit*.xml`, and
pass the path as a separate argument: the `--xunit-output=<path>` form lets
Swift Testing overwrite the XCTest report.
