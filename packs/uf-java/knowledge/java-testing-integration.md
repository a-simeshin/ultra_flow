---
type: Reference
title: "Real integration tests"
topic: java-testing-integration
version: 4
tags: [java, java17, java25, testing, integration, db]
---
# Real integration tests

Run integration tests on the production engine in Testcontainers, not H2. H2
is faster to start, but its compatibility mode covers syntax, not behaviour:
`jsonb`, `ON CONFLICT`, deferred constraints, sequences and PostgreSQL DDL in
Flyway migrations differ or fail, and rewriting a query until H2 accepts it
stops testing the real query. Keep H2 only for code that barely touches SQL.
`@DataJpaTest` swaps in an embedded database unless replacement is turned
off, so check which engine the test actually ran on.

A JUnit-managed `@Container` stops while a cached context still uses it
(Context7: Spring Boot Testcontainers lifecycle), and Boot's advice to make
containers beans holds for one context only: with several cached contexts,
a container shared between them stops when the first context closes or is
evicted. The robust default is one JVM-wide container started in a static
initializer and handed to Spring through `@ServiceConnection` or connection
details, with data cleaned per test instead of per container.

Let Flyway or Liquibase own the schema in tests as in production; Hibernate
only validates.

Checked 2027-01-01 against [spring-testing-skills: Testcontainers for JPA tests](https://github.com/spring-ai-community/spring-testing-skills/blob/main/skills/spring-jpa-testing/references/testcontainers.md),
[task-manager-api#83: stale context cache across container classes (2026)](https://github.com/mariohenriquep/task-manager-api/issues/83),
[velocity-api PR #125: singleton containers (2026)](https://github.com/jakub-jurkian/velocity-api/pull/125)
and [vienna-pulse-v2 PR #48: bean container stopped by a closing context (2026)](https://github.com/vlad-dancea/vienna-pulse-v2/pull/48).
