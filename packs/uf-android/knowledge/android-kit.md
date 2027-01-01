---
type: Reference
title: "Android project conventions"
topic: android-kit
version: 1
tags: [kotlin, android, agp9, code]
---
# Android project conventions

Read the Android Gradle Plugin version, SDK levels and Compose BOM in the
module build and version catalog. Use Context7 for APIs at those versions.
Confirm the Android plugin when detection relies on a module's manifest
or ProGuard rules. Select the framework explicitly for other layouts.

Keep Compose rendering separate from effects. Hoist screen state to the
owner that survives the required lifecycle transitions. Let ViewModel
coordinate work and keep Room, DataStore and network access behind
repositories. Keep navigation arguments small enough to restore after
process death.
