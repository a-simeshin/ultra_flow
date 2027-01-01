---
type: Reference
title: "Testing a Spring Boot write before release"
topic: spring-boot-testing
version: 1
tags: [java, spring-boot, spring-boot4, testing, db, integration]
---
# Testing a Spring Boot write before release

For an order update, exercise Spring Security with both the owner and a
different authenticated customer who has the same role. Send the same
valid request through the configured filter chain, changing only the
identity. Check the denial and read back the unchanged order. An invalid
request or a missing CSRF token can produce an error before the ownership
check runs. Keep pure pricing cases in fast Java tests.

Use a focused Spring Data JPA test against the production database engine
in Testcontainers with a Boot service connection (`@ServiceConnection`).
Verify the engine actually selected by the test. Flush the write, clear the
persistence context and reload it. Otherwise a cached entity can conceal
a missing column mapping. For deferred constraints or after-commit work,
commit and observe from a new transaction, with explicit cleanup. Reserve
that extra cost for behavior a rollback test cannot exercise.

Treat a repository replaced by legacy `@MockBean` or Boot 4's supported
`@MockitoBean` as a gap in persistence coverage. Check the target before
acting on a token hit. Replacing an outbound mail client in a web test
can be a useful isolation choice. Replacing the repository cannot establish
that an update filters by customer or that a unique index rejects duplicates.

Give Flyway or Liquibase sole ownership of schema changes. Run the same
migrations on a blank database and on a sanitized previous-release schema
with representative rows. A fresh install misses backfills that fail on
old data. For rolling deployments, first add a compatible column, exercise
the previous binary against the expanded schema, then switch reads after
backfill. Drop the old column only once rollback no longer needs it. The
extra release buys a usable rollback window.

Checked 2027-01-01 against the [Spring Boot 4.0 migration guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide),
[Spring Security tests](https://docs.spring.io/spring-security/reference/servlet/test/method.html),
[Boot 4.0 Testcontainers guidance](https://docs.spring.io/spring-boot/4.0/reference/testing/testcontainers.html),
[transactional test pitfalls](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
[Boot 4.0 schema initialization](https://docs.spring.io/spring-boot/4.0/how-to/data-initialization.html),
[Flyway migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations)
and [OpenStack's 2025.1 rolling upgrade practice](https://docs.openstack.org/glance/2025.1/admin/db.html).
