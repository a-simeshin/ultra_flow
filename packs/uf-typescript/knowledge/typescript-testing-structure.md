---
type: Reference
title: "TypeScript test doubles, time and type-level tests"
topic: typescript-testing-structure
version: 2
tags: [typescript, typescript6, typescript7, testing]
---
# TypeScript test doubles, time and type-level tests

Vitest is the default runner for new TypeScript projects: it shares Vite's
ESM and TypeScript pipeline with the app. Like Vite, it strips
types without checking them, so CI runs the compiler as a separate gate.
Write type-level tests with `expectTypeOf` in `*.test-d.ts` files and run
them in typecheck mode; they are checked by the compiler, not executed.

Mock HTTP at the network boundary with MSW instead of `vi.mock` on the
client module. The code under test keeps its real fetch client and
serialization, and the handlers double as a description of the API. Module
mocks under ESM are hoisted and tied to import paths, so they break on a
refactor that changes nothing observable; keep them for modules with no
injectable seam, and prefer passing the dependency in.

When elapsed time is the behavior, use fake timers and advance them with
the async variants so pending promises settle between timers. Otherwise wait
for the state change, never a fixed delay.

When CI reads a JUnit report, prove it once: the report lists the executed
tests, and a deliberately broken assertion appears in it as a failure.
