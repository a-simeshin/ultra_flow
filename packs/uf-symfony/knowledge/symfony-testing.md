---
type: Reference
title: "Symfony tests and analysis"
topic: symfony-testing
version: 3
tags: [symfony, symfony8, php, testing, integration, db]
---
# Symfony tests and analysis

`loginUser` stores a test token in the session and never runs the
authenticator, so a broken login passes every test that uses it. Cover the
real login path and anonymous requests with their own tests.

Call `$entityManager->clear()` before asserting a persisted value: without
it Doctrine's identity map returns the object the test just wrote, and the
assertion passes even if the flush stored nothing.

Use PHPStan with phpstan-symfony (and phpstan-doctrine) as the single type
gate, pointed at the dev container XML in `var/cache/dev` warmed before
analysis. Add Psalm only in taint mode where injection paths matter:
running both doubles baseline work for little signal.
