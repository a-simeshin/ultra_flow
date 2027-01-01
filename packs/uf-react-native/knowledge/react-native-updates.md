---
type: Reference
title: "Deciding whether an Expo update needs a new binary"
topic: react-native-updates
version: 2
tags: [react-native, react-native088, expo58, typescript, ci]
---
# Deciding whether an Expo update needs a new binary

Expo's default runtime version policy is `appVersion`; the docs still call
`fingerprint` experimental. Use `fingerprint` anyway when native
dependencies or config plugins change between patch releases. A config
plugin can add a permission declaration with no edit under `ios/` or
`android/`, and under `appVersion` nothing stops an update that needs it
from reaching an old binary, which then crashes or fails at the prompt.
`appVersion` saves builds when native inputs change harmlessly but needs a
person to catch every native change. Whichever you pick, keep it: mixing
policies across builds can serve updates to binaries that crash on boot.

A Jest mock of a permission cannot show a missing native declaration;
check the system prompt on an installed release build (Maestro) when a
fingerprint changes.
