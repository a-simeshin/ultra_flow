---
type: Reference
title: "Kotlin project conventions"
topic: kotlin-kit
version: 2
tags: [kotlin, kotlin2, code]
---
# Kotlin project conventions

Give every coroutine an owner. Launch work in a scope that belongs to a
component with a lifecycle (a ViewModel, a request, an application-level
scope injected into the class) and never in `GlobalScope`. An injected scope
lets the caller cancel the work and lets a test substitute a `TestScope`;
`GlobalScope` does neither and leaks work past its owner. The trade-off is one
more constructor parameter for classes that must outlive their caller.

Inject dispatchers instead of naming `Dispatchers.IO` or `Dispatchers.Default`
inside the class. A class that does blocking work moves itself off the caller's
thread with `withContext(injectedDispatcher)`, so every suspend function is
safe to call from any thread. Tests then pass a test dispatcher and skip real
delays.

Never swallow `CancellationException`. Catch the specific exceptions you
expect (`IOException`, a domain error) rather than `Exception` or `Throwable`.
When a catch-all is unavoidable, rethrow cancellation first. `runCatching`
catches every `Throwable`, including cancellation, so inside a coroutine it
keeps a cancelled job running; do not wrap suspending calls in it unless you
rethrow `CancellationException` from the failure branch. Loops over blocking
work call `ensureActive()` so cancellation can take effect between items.
