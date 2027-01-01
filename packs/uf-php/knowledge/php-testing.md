---
type: Reference
title: "PHPUnit tests and reports"
topic: php-testing
version: 1
tags: [php, php84, testing, ci]
---
# PHPUnit tests and reports

Keep fast examples independent of wall time, process globals and execution
order. Use strict comparisons where a numeric string would break the contract.
Give data sets descriptive names so the failing case appears in CI.

Run PHPUnit against the project test directory. Use --stop-on-failure for
quick feedback and run the complete suite before merging. Write a fresh
JUnit report with --log-junit junit.xml and archive it even on failure.
