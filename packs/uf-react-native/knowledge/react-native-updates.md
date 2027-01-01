---
type: Reference
title: "Deciding whether an Expo update needs a new binary"
topic: react-native-updates
version: 1
tags: [react-native, react-native088, expo58, typescript, ci]
---
# Deciding whether an Expo update needs a new binary

Compare the candidate's native fingerprint with the installed build on
each target platform. Default to fingerprint-based runtime versions when
native dependencies change often. A config plugin can change a permission
declaration without a single edit under ios or android. A manual app
version policy saves builds when inputs change harmlessly, but requires
someone to catch every native change before publishing.

Investigate a mismatch before shipping. If the scanner now needs a native
module or a new iOS permission explanation, build and distribute the new
binary first. Keep a fix for users on the previous runtime on a compatible
branch. For a JavaScript-only fix, load the candidate through EAS Update
on a preview build with the same runtime and production settings. Cold
start it and repeat the [permission recovery check](react-native-testing.md).

Start with a small production rollout. Compare startup failures and scanner
completion by platform, runtime and update ID against the previous update.
Pause expansion if startup succeeds but fewer people finish scanning.
Keep the last compatible update available and test that it can read any
local data written by the candidate before relying on rollback.

Checked 2027-01-01 against [Expo's fingerprint analysis (2025)](https://expo.dev/blog/understanding-and-comparing-fingerprints-in-expo-apps),
[production update playbook (2026)](https://expo.dev/blog/the-production-playbook-for-ota-updates),
[runtime compatibility](https://docs.expo.dev/eas-update/runtime-versions/) and
[staged rollouts](https://docs.expo.dev/eas-update/rollouts/).
