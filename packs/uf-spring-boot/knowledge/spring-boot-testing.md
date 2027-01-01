---
type: Reference
title: "Testing a Spring Boot write before release"
topic: spring-boot-testing
version: 2
tags: [java, spring-boot, spring-boot4, testing, db, integration]
---
# Testing a Spring Boot write before release

Ownership test: send the same valid request (with its CSRF token) through the
configured filter chain as the owner and as another customer with the same
role, changing only the identity. An invalid body or a missing token is
rejected before the ownership check runs, so the denial would pass for the
wrong reason. Read the order back unchanged.

Run migrations on a blank database and on a sanitized previous-release schema
with representative rows: a fresh install misses backfills that fail on old
data. For rolling deployments use expand, migrate, contract: add the
compatible column, run the previous binary against the expanded schema,
switch reads after the backfill, and drop the old column only when rollback
no longer needs it. The extra release buys a rollback window.

When a dependency starts crossing feature packages, guard it with an ArchUnit
rule and prove the rule once by adding a forbidden import and watching it
fail in the wrapper's JUnit report; a dependency declaration alone does not
show the rule is discovered.

Checked 2027-01-01 against [OWASP API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization),
[Glance zero-downtime database upgrades](https://docs.openstack.org/glance/latest/admin/zero-downtime-db-upgrade.html),
[Martin Fowler: Parallel Change](https://martinfowler.com/bliki/ParallelChange.html)
and [ArchUnit releases (1.5.1)](https://github.com/TNG/ArchUnit/releases).
