---
type: Reference
title: "Keep NestJS guards in the release test"
topic: nestjs-guards
version: 1
tags: [nestjs, nestjs12, typescript, http, integration, testing]
---
# Keep NestJS guards in the release test

When a Nest application uses global authentication and authorization,
import the production root module for the access tests. Keep the same
bootstrap configuration as the server. Replace the external identity
lookup at its provider boundary and leave both guards in place. A feature
module compiled alone can omit the global guard entirely. A shared guard
override can silently grant access to every request in the suite.

For a protected write, send the same valid payload as an anonymous caller,
a reader and a writer. Check for 401, 403 and success respectively, then
verify that only the writer changed the record. Include a public endpoint
as a control. This catches both an accidental public exemption and a
global policy that locks everyone out. With Nest's authentication and
authorization modules, exercise the production import order because the
second guard needs the identity established by the first.

Use small provider tests for the remaining role combinations. Booting the
whole app for every row is expensive. Before release, run the HTTP cases
with the production adapter and one real sign-in against a test identity
service. The provider double makes the fast tests deterministic but leaves
cookie handling and identity configuration unverified.

Checked 2027-01-01 against the [Nest testing guide (December 2026)](https://github.com/nestjs/docs.nestjs.com/blob/cb16a8990282edaee73418521ed56c0f8c030588/content/fundamentals/unit-testing.md),
the [authentication guidance](https://docs.nestjs.com/security/authentication)
and the [Nest 12 migration guide](https://docs.nestjs.com/migration-guide).
