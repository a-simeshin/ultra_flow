---
type: Reference
title: "Symfony kernel and HTTP tests"
topic: symfony-testing
version: 1
tags: [symfony, symfony8, php, testing, integration]
---
# Symfony kernel and HTTP tests

Use kernel tests to verify container wiring and an HTTP client for routing,
firewall and access decisions. A loginUser shortcut skips credential checks.
Cover the real authentication path and anonymous requests separately.

Run PHP CS Fixer in dry-run mode during checks. Keep PHPStan and Psalm
configured for the same source roots and exclude generated container code.
Generate the Composer autoloader before running Psalm.
