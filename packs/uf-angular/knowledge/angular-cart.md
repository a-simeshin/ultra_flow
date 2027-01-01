---
type: Reference
title: "Angular tests and the JUnit gate"
topic: angular-cart
version: 3
tags: [angular, angular22, typescript, frontend, testing]
---
# Angular tests and the JUnit gate

uf runs `npm test -- --watch=false`, that is `ng test` with the Vitest
unit-test builder, and passes no reporter. The base TypeScript pack's
`--reporter=junit --outputFile=junit.xml` are Vitest flags; `ng test`
spells them `--reporters` and `--output-file`. Set `reporters: ["junit"]`
and `outputFile` in the test target of `angular.json` (or in the
`runnerConfig` file). After a Karma to Vitest migration the karma-junit
settings no longer apply: break one assertion and find that case in fresh
XML before trusting the gate.

Do not run `vitest` directly to save time: it skips the builder's template
compilation and the CLI's file selection, so it tests a different set of
files than the gate.
