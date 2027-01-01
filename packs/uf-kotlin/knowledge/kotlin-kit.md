---
type: Reference
title: "Kotlin project conventions"
topic: kotlin-kit
version: 1
tags: [kotlin, kotlin2, code]
---
# Kotlin project conventions

Check the Gradle plugins, version catalog and dependency locks before
choosing a library. Look up APIs in Context7 at the resolved versions.
A Kotlin DSL build file is a detection hint. Confirm that the module
actually compiles Kotlin before accepting the stack.

Keep nullable values at the boundary where absence has meaning. Convert
untrusted input to validated domain types before launching work. Give each
coroutine a scope with an owner and preserve cancellation across error
handlers. Keep serialization and persistence models out of public services.

Prefer the project's Gradle wrapper over a system installation when approving
commands. Use ktlint for formatting or the existing Spotless tasks when they
own formatting. Confirm that detekt and OWASP Dependency-Check are configured
before approving their tasks. Propose missing plugins separately for review.
