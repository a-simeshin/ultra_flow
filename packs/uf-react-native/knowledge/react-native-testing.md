---
type: Reference
title: "Testing permission recovery in an Expo app"
topic: react-native-testing
version: 1
tags: [react-native, react-native088, expo58, typescript, code, testing]
---
# Testing permission recovery in an Expo app

Keep the Expo Router screen responsible for navigation. Give the scanner
feature one place to interpret camera access and refresh it when the app
returns from Settings. A cached grant can outlive the permission. Mount
the camera only after a grant, and keep manual entry available when the
user declines. Distinguish a denial that permits another prompt from one
that requires Settings, or the retry button can lead nowhere.

Exercise those transitions with jest-expo and React Native Testing Library.
Substitute the camera boundary, keep the screen mounted, and change the
permission between background and foreground. Find the recovery action by
its accessible name and check that the user can finish the task. Counting
calls to a permission request misses a screen stuck on its loading state.

Reserve a Maestro flow on each platform for the system prompt and return
from Settings. Start from reset permissions in an installed release build
and inspect the actual permission explanation. Device runs cost more, but
a Jest mock cannot expose a missing native declaration. Use a physical
device when the assertion depends on capturing an image.

Checked 2027-01-01 against [Expo's mobile testing comparison (2026)](https://expo.dev/articles/testing-and-previewing/mobile-app-testing),
[permission guidance (2026)](https://docs.expo.dev/guides/permissions/),
[Expo unit testing](https://docs.expo.dev/develop/unit-testing/) and the
[React Native testing overview (2026)](https://reactnative.dev/docs/testing-overview).
