---
type: Reference
title: "Kotlin project conventions"
topic: kotlin-kit
version: 4
tags: [kotlin, kotlin2, code]
---
# Kotlin project conventions

`runCatching` around suspending calls swallows cancellation, and the
standard library still has no cancellation-aware variant (requested since
2020), so keep suspend calls outside the block or use a small project helper
that rethrows `CancellationException`.

uf runs detekt as the Kotlin validator, and its
`SuspendFunSwallowedCancellation` rule catches this, but it is inactive in
detekt's default config (1.23 and the 2.0 alphas). Enable it in the project's
`detekt.yml`; the cost is a finding on every legitimate wrapper, which then
needs a suppression with a reason.

Scopes, dispatchers and cancellation basics: Context7 kotlinx.coroutines.
