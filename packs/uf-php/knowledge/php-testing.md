---
type: Reference
title: "PHPUnit tests and reports"
topic: php-testing
version: 4
tags: [php, php84, testing, ci]
---
# PHPUnit tests and reports

PHPUnit 12 ignores doc-comment annotations. A leftover `@dataProvider`
fails loudly with `ArgumentCountError`, but a leftover `@before`, `@after`
or `@test` is silently skipped, and so is a `#[DataProvider]` attribute
without its `use` import. Migrate with Rector's PHPUnit sets before the
upgrade and grep for `@` tags that survived.

By default PHPUnit reports risky tests and warnings without failing, and
allows output. Set `failOnRisky`, `failOnWarning` and
`beStrictAboutOutputDuringTests` in `phpunit.xml` so the gate fails on
them. Run the full suite in random order: it exposes order-dependent tests,
at the cost of needing the seed to reproduce a failure.
