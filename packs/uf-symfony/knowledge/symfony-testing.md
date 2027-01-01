---
type: Reference
title: "Symfony kernel and HTTP tests"
topic: symfony-testing
version: 2
tags: [symfony, symfony8, php, testing, integration]
---
# Symfony kernel and HTTP tests

Use kernel tests to verify container wiring and the HTTP test client for
routing, firewall and access decisions. `loginUser` puts a test token in the
session and never runs the authenticator, so cover the real login path and
anonymous requests with their own tests. It also does not work with
stateless firewalls other than `access_token`.

Use PHPStan with phpstan-symfony (and phpstan-doctrine when Doctrine is
present) as the single type gate. Point it at the dumped dev container XML
in `var/cache/dev`, warmed before analysis, so it resolves service and
parameter types; excluding the container loses exactly that. Add Psalm only
in taint mode where injection paths matter: running both analysers on the
same code doubles the baseline work for little extra signal.
