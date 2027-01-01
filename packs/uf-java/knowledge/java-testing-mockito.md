---
type: Reference
title: "When to use Mockito"
topic: java-testing-mockito
version: 2
tags: [java, java17, java25, testing, mocking]
---
# When to use Mockito

Mock a collaborator only when its real behaviour is hard to provoke or
irrelevant to the test: an outbound client that must fail, a clock, a
notification sender whose failure must not roll back the main write. Do not
mock what the test is meant to prove. A mocked repository cannot show that a
query filters by owner or that a constraint rejects a duplicate; those belong
in integration tests against the real engine.

Verify state, not interactions. Assert the returned value, the persisted row
or the emitted event; reach for `verify` only when the call itself is the
outcome (a message sent, a payment requested) and then check its arguments,
not just that it happened. Tests that count `save` calls break on every
refactoring and pass on wrong data.

Keep business rules in plain classes that a unit test can construct without
Spring, so most unit tests need no mocks at all. In Spring tests replace a
bean with `@MockitoBean` (Boot 4 removed `@MockBean`) and only at the
boundary. Never write mock tests to lift a coverage number.

On JDK 21 and later the JDK restricts agents attached at runtime, so load
Mockito as an explicit `-javaagent` in the test JVM (see the build page).

Checked 2027-01-01 against [Martin Fowler: Mocks Aren't Stubs](https://martinfowler.com/articles/mocksArentStubs.html),
[Spring Boot 4.0 migration guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide),
[Spring `@MockitoBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
and [Mockito instrumentation on Java 21+](https://github.com/mockito/mockito/blob/main/mockito-core/src/main/java/org/mockito/Mockito.java).
