---
type: Reference
title: "Keeping SwiftUI list updates local"
topic: swiftui-updates
version: 1
tags: [swift, swiftui, swiftui62, code, testing]
---
# Keeping SwiftUI list updates local

For a feed with live progress, keep the list responsible for membership
and order. Read each item's changing progress in the smallest view that
draws it. Reading every progress value while building the parent can make
one download refresh the entire list. Preserve stable item identity so a
reorder keeps row state with its item.

Keep transient expansion state private to the row when it should disappear
with the row. When selection must survive filtering, store the selected ID
in the parent. That costs coordination, but gives the screen one owner
for a decision that spans rows. Test by selecting an item, inserting a
sibling ahead of it and checking which detail opens.

Before splitting views further, record the same scroll and progress updates
on a device with the SwiftUI instrument. Follow the cause of frequent
updates separately from slow body evaluations. Compare hitch counts and
row updates after the change with the same data and interaction. Extra
view boundaries buy little when decoding images dominates the trace.

Checked 2027-01-01 against [Optimize SwiftUI performance with Instruments (WWDC25)](https://developer.apple.com/videos/play/wwdc2025/306/)
and [SwiftUI state ownership](https://developer.apple.com/documentation/swiftui/state).
