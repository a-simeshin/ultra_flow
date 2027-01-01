---
type: Reference
title: "Kotlin testing practices"
topic: kotlin-testing
version: 2
tags: [kotlin, kotlin2, testing]
---
# Kotlin testing practices

Wrap every coroutine test in `runTest` and use exactly one
`TestCoroutineScheduler` per test. Pass `StandardTestDispatcher(testScheduler)`
(or `UnconfinedTestDispatcher(testScheduler)`) into every class that takes a
dispatcher. A dispatcher created without that argument gets its own scheduler:
its delays are not skipped by `advanceUntilIdle`, and the test hangs or passes
by timing luck. When `Dispatchers.setMain` is used (a JUnit rule for
ViewModel code), create all other test dispatchers after it, because test
dispatchers built as class properties run before the rule and get a separate
scheduler.

Prefer `StandardTestDispatcher` when the test is about ordering or
concurrency, since it queues coroutines like production code does. Use
`UnconfinedTestDispatcher` for simple state tests where eager execution keeps
the test short.

Test both sides of a deadline with virtual time. `advanceTimeBy(n)` runs tasks
scheduled strictly before `now + n`; a task due exactly at the deadline runs
only after `runCurrent()`. Without that call a boundary test passes for the
wrong reason. Inject the clock too: read time from `testScheduler.timeSource`
or an injected `Clock`, so virtual time and the code's notion of now agree.

Give never-ending collectors (a flow observed for the whole test) the test's
`backgroundScope`, which is cancelled when the test ends; launched in the test
scope they keep `runTest` waiting. Assert on observable results such as
`StateFlow.value` and fake repositories rather than MockK call counts, which
break on refactors that keep behaviour intact.
