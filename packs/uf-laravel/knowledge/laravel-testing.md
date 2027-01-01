---
type: Reference
title: "Laravel feature tests and analysis"
topic: laravel-testing
version: 1
tags: [laravel, laravel13, php, testing, integration]
---
# Laravel feature tests and analysis

Exercise routes through middleware with a test database and factories.
Cover guest, forbidden and authorized requests. An actingAs test assumes
authentication succeeded, so keep a separate sign-in test.

Use Pint in test mode for CI. Install Larastan as a development dependency
and include vendor/larastan/larastan/extension.neon in phpstan.neon. The PHP
pack's PHPStan validator then uses the Laravel extension. Keep application
boot independent of production credentials during analysis.
