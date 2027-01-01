---
type: Reference
title: "Type boundaries and compiler directives"
topic: typescript-patterns-typing
version: 1
tags: [typescript, typescript6, typescript7, code, typing]
---
# Type boundaries and compiler directives

Treat external data as unknown until validation succeeds. Narrow it once at
the boundary and pass the validated value to the rest of the application.
For operations with multiple outcomes, give each outcome a distinct tag and
handle every case. A new case should expose incomplete callers at compile time.

Use the TypeScript grammar for .ts and the TSX grammar for .tsx. Preserve
directives that tools consume under B11, including `// eslint-disable*`,
`// @ts-expect-error`, `// @ts-ignore`, `/// <reference>`,
`/* webpackChunkName */` and `// prettier-ignore`. Keep suppressions narrow.
Prefer `@ts-expect-error` for a negative type test so a disappearing error
breaks the test.

Check eslint-plugin-jsdoc for `jsdoc/require-jsdoc` before enforcing B11.
If the rule mandates comments on internal declarations, agree on a narrower
scope with the team before changing its configuration.
