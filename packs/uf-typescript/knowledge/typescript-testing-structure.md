---
type: Reference
title: "Deterministic TypeScript tests and JUnit reports"
topic: typescript-testing-structure
version: 1
tags: [typescript, typescript6, typescript7, testing]
---
# Deterministic TypeScript tests and JUnit reports

Assert the observable result of a public operation. For asynchronous work,
wait for the state change or completion signal. A fixed delay with
`waitForTimeout` or `setTimeout` makes fast runs slower and can still fail on
a busy runner. When elapsed time is the behavior under test, control the clock.

Review `jest.mock` and `vi.mock` calls for dependencies that can run directly.
Exercise persistence against an isolated store. Replace diagnostic
`console.log` calls with assertions that identify the unexpected value.

Use a single run of Vitest with `--reporter=junit` and an explicit XML output
file. For Jest projects, configure jest-junit and override both check commands
to use the project's Jest script. Check that the report contains executed
tests and that a deliberately broken assertion appears as a failure.
