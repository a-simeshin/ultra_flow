---
type: Reference
title: "Symfony services and controllers"
topic: symfony-services
version: 2
tags: [symfony, symfony8, php, code, http]
---
# Symfony services and controllers

Keep controllers thin: routing, input mapping and response only, with the
work in services injected through the constructor. Choose among several
implementations of one interface with `#[AsAlias]` on the default class and
`#[Target]` on the argument. Since Symfony 8.1 matching a named alias by
argument name alone is deprecated, and `#[Target]` fails loudly on a typo
where a name match would silently fall back.

Decide access with voters on the resource (`#[IsGranted]` with a subject),
not with role checks in the controller, so the rule lives in one tested
place.

Keep every `symfony/*` package on one minor through `extra.symfony.require`
and upgrade them together; a few packages such as the Monolog bundle
version independently. Apply `composer recipes:update` on a clean tree and
review the recipe diff with the bundle configuration in its own commit.
