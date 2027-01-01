---
type: Reference
title: Test Flutter screen state and platform boundaries
topic: flutter-kit
version: 2
tags: [flutter, flutter3, frontend, testing]
---
# Test Flutter screen state and platform boundaries

Fake the repository, not the view model. Inject the fake where the app
injects the real one: a `ProviderScope` override for Riverpod, a
`Provider.value` for provider, the constructor for a plain view model. The
widget test then runs the real view model and catches state bugs that a
mocked view model hides. Hand-written fakes that implement the repository
interface outlive mocks built with mocktail, which break on every signature
change; keep mocks for collaborators such as the router.

Control response timing with a `Completer` inside the fake. Pump the screen,
assert the loading state, complete the future with an error, tap retry,
complete it with data, then assert the rendered result and the route. This
pins every visible state without depending on how many frames a rebuild
takes. Do not call `pumpAndSettle` while a spinner or other endless
animation is on screen: it throws. Pump a known number of frames or a
duration instead, and settle only after the animation is gone.

Keep error permutations in widget tests, which are fast and run without a
device. Reserve device or emulator runs for the release-critical path
through a real plugin, such as saving and reopening a file. `integration_test`
cannot tap native UI (permission dialogs, notifications, platform views):
use Patrol on those paths and accept its extra setup and slower runs.

Checked 2027-01-01 against Flutter's [testing case study](https://docs.flutter.dev/app-architecture/case-study/testing),
[testing overview](https://docs.flutter.dev/testing/overview),
[pumpAndSettle reference](https://api.flutter.dev/flutter/flutter_test/WidgetTester/pumpAndSettle.html)
and Riverpod's [testing guide](https://riverpod.dev/docs/how_to/testing).
