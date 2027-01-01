---
type: Reference
title: "Android testing practices"
topic: android-testing
version: 2
tags: [kotlin, android, agp9, testing]
---
# Android testing practices

Run Compose behaviour tests on the JVM with Robolectric by default and keep
the emulator for what needs a real device: system UI such as edge-to-edge or
picture-in-picture, `WebView`, and pixel-exact screenshots. Robolectric tests
start in seconds and do not flake on device state; the trade-off is lower
rendering fidelity. ViewModels and repositories need neither: test them as
plain JVM code with fakes.

Check state restoration with `StateRestorationTester` instead of rotating a
device or recreating the activity. It saves and restores the composable's
state in one step, so a `rememberSaveable` bug shows up without a slow and
flaky configuration change. Check large fonts, dark theme and narrow widths
with `DeviceConfigurationOverride` around the content under test.

Synchronise on the right clock. Compose tests advance a virtual clock and wait
for idle by themselves. For Compose state, use
`mainClock.advanceTimeUntil`; for work outside Compose (data loading,
measure and draw of Views), use `waitUntil` or its node-count helpers. A
`CountDownLatch` or `Thread.sleep` does not advance the test clock and
produces hangs or flaky passes.

Lint checks only the default variant. In a project with flavours, run lint for
the variant that ships, in CI, because lint is not part of the build. A
baseline exists so that only new issues fail the build: fix a new finding or
suppress it at the call site with a reason, and regenerate the baseline only
to drop issues that were fixed.
