---
type: Reference
title: "Kotlin testing practices"
topic: kotlin-testing
version: 4
tags: [kotlin, kotlin2, testing]
---
# Kotlin testing practices

Test both sides of a deadline. Advance virtual time to just before it and
assert nothing happened, then reach it and call `runCurrent()` before
asserting: a task due exactly at the deadline is still queued after
`advanceTimeBy`, so the "after" assertion can pass for the wrong reason.
Keep this manual control to boundary tests: the coroutines maintainers are
discussing replacing `runCurrent` and `advanceUntilIdle`, and most tests only
need `runTest` to idle by itself.

Inject the clock (`kotlin.time.Clock`, or `testScheduler.timeSource` in the
test) so the code's notion of now follows virtual time.

Prefer fakes and state assertions over MockK call counts (Context7: Android
test doubles).

Dispatcher and scheduler mechanics: Context7 kotlinx-coroutines-test.
