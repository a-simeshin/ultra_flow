---
type: Reference
title: "PHPUnit tests and reports"
topic: php-testing
version: 2
tags: [php, php84, testing, ci]
---
# PHPUnit tests and reports

Declare test metadata with PHP attributes such as `#[Test]` and
`#[DataProvider]`. PHPUnit 12 removed doc-comment annotations, so a
`@dataProvider` comment silently stops applying and the test runs without
data or not at all. Migrate annotations before upgrading; Rector's PHPUnit
annotations-to-attributes set does most of it. Projects on Pest keep Pest's datasets and runner instead.

Give data sets string keys so the failing case is named in CI output. Use
strict comparisons where a numeric string would satisfy a loose one.

Turn on the strict settings in `phpunit.xml`: fail on risky tests and
warnings, and forbid output during tests. They default to off, so a test
without assertions or one that prints noise passes unnoticed. Run in random
order at least in the full suite: it exposes tests that depend on global
state or on an earlier test, at the cost of a failure that needs the seed
to reproduce.
