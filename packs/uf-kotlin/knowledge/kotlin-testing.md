---
type: Reference
title: "Kotlin testing practices"
topic: kotlin-testing
version: 1
tags: [kotlin, kotlin2, testing]
---
# Kotlin testing practices

Run the smallest relevant Gradle test task first. For JVM modules, narrow
the run with a test filter during development and run the complete suite
before delivery. Keep Gradle's native JUnit XML under the module's
`build/test-results/<task>` directory.

Use a shared test scheduler for collaborators that exchange events. Advance
virtual time to a deadline and check both sides of it. Inject clocks and
random sources so failures can be reproduced. Prefer results and observable
state over MockK call counts or reflection into private fields.
