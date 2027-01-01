---
type: Reference
title: Test Flutter screen state and platform boundaries
topic: flutter-kit
version: 3
tags: [flutter, flutter3, frontend, testing]
---
# Test Flutter screen state and platform boundaries

`integration_test` cannot tap native UI: permission dialogs,
notifications, WebViews and system settings. Use Patrol (4.x) for the
release paths that cross them and accept its extra native setup and
slower runs; keep everything else in widget tests, which uf's `flutter
test` gate runs without a device.
