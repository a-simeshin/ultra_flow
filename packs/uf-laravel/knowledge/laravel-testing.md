---
type: Reference
title: "Laravel tests, queues and analysis"
topic: laravel-testing
version: 3
tags: [laravel, laravel13, php, testing, integration, messaging]
---
# Laravel tests, queues and analysis

The Laravel skeleton ships every queue connection with
`'after_commit' => false`; turn it on (Context7: laravel queues, jobs and
database transactions) and keep a test that a rolled-back transaction
leaves no job.

`actingAs` skips authentication, so keep one test that signs in through
the real guard.

The pack lints with `pint --test`. The PHP pack's PHPStan validator needs
Larastan to understand Laravel (Context7: larastan); keep application boot
free of production credentials during analysis.
