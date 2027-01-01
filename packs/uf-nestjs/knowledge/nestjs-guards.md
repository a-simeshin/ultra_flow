---
type: Reference
title: "Keep NestJS guards in the release test"
topic: nestjs-guards
version: 3
tags: [nestjs, nestjs12, typescript, http, integration, testing]
---
# Keep NestJS guards in the release test

**Runner.** Nest 12 CommonJS projects still get Jest; swap uf's Vitest test
and check commands as the uf-typescript pack describes (Context7: nestjs
migration guide, Jest on Node).

**Access tests.** Nest's authorization guide shows the end-to-end test
through the root module (Context7: nestjs authorization testing). The trap
is the shortcut around it: a test that compiles one feature module has no
global guards, and `overrideGuard` on the authentication guard (the pack
flags it) can grant every request, so access tests stay green with the
policy gone. Replace only slow or external dependencies (password hasher,
identity lookup), check that only the permitted caller changed the record,
and add a public endpoint as a control against a default-deny policy
locking everyone out.
