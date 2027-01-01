---
type: Reference
title: "Android testing practices"
topic: android-testing
version: 1
tags: [kotlin, android, agp9, testing]
---
# Android testing practices

Run local unit tests for state transitions, then use instrumented tests
for device behavior. Pick the actual product flavor and build type in
projects with custom variants. Run Android lint against the same variant
and review new findings before changing any baseline.

Drive Compose tests through semantics and wait for observable state. Cover
rotation, restored state, large fonts and accessibility labels. Avoid
sleeping on the UI thread. The pack fixtures use SDK 36 and local unit
tests, so doctor needs the SDK but no emulator.
