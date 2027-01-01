---
type: Reference
title: "Android testing practices"
topic: android-testing
version: 4
tags: [kotlin, android, agp9, testing]
---
# Android testing practices

Which UI tests run on Robolectric and which on a device: Context7 Android
Robolectric strategies.

uf's lint command runs `lintDebug`. It does not see code or resources that
exist only in the release variant, so add `lintRelease` when the project has
`src/release/`, release-only manifests or resources. Do not replace
`lintDebug` with it: that drops `src/debug/` and the test source sets. Commit
the lint baseline (Context7: Android lint baseline) and regenerate it only on
purpose, never inside a failing CI job.

State restoration, configuration overrides and the test clock: Context7
Compose testing.
