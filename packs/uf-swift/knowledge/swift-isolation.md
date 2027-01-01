---
type: Reference
title: "Choosing isolation for a Swift feature"
topic: swift-isolation
version: 1
tags: [swift, swift62, code, testing]
---
# Choosing isolation for a Swift feature

Keep presentation state and its mutations on the main actor. In a UI target
with Swift 6.2, prefer main actor isolation by default. Check each target's
language mode and isolation settings before moving code between an app and
a shared package. A library that serves concurrent clients has different
defaults to choose from. Use Context7 for APIs at the resolved versions.

Start with a single task that awaits I/O. Making a decoder asynchronous
alone can still leave its CPU work on the caller's actor. If a device trace
shows decoding stalls frames, move that computation across an explicit
concurrency boundary. Pass an immutable snapshot in and return a value.
This costs scheduling and sometimes copying, so keep small transforms local.

Before shipping, exercise two overlapping refreshes in Swift Testing.
Control completion order through the loader, finish the newer request
first and assert that the older result cannot replace it. A race-free build
cannot prove this property because the actor can run other work at an await.
Repeat the device trace with the same payload to check the frame budget.

Checked 2027-01-01 against [Embracing Swift concurrency (WWDC25)](https://developer.apple.com/videos/play/wwdc2025/268/)
and [Swift 6.2 Released (2025)](https://www.swift.org/blog/swift-6.2-released/).
