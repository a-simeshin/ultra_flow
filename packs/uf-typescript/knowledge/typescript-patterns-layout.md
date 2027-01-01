---
type: Reference
title: "TypeScript toolchain and lint selection"
topic: typescript-patterns-layout
version: 3
tags: [typescript, typescript6, typescript7, build, config, testing]
---
# TypeScript toolchain and lint selection

**Typecheck on a solution-style tsconfig.** The Vite and Vue templates ship
a root `tsconfig.json` with `"files": []` and `references`. Plain
`tsc --noEmit` there checks zero files and exits 0, so uf's typecheck
passes on anything. Run `tsc -b` (or `tsc -p` per referenced config) and
confirm once with `tsc --noEmit --listFiles` that your sources are listed.

**Typed lint on TypeScript 7.** TypeScript 7.0 has no compiler API, so
typescript-eslint cannot load it. Default: keep typed ESLint by installing
TypeScript 6 under the `typescript` name and the native compiler under
another name for builds. uf's lint command reads `typescript/package.json`
and switches to Biome at major 7, so this alias also keeps the gate on
ESLint. The cost is two compilers and a slower lint. typescript-eslint
added an experimental native backend for TypeScript 7.1 in December 2026;
switch when it is stable. Oxlint with tsgolint covers almost all typed
rules but no ESLint plugins; Biome covers far fewer. List the typed rules
the project enables before switching.

**Test command.** uf runs `npm test -- --reporter=junit
--outputFile=junit.xml`, which are Vitest flags. A Jest project (NestJS 12
CommonJS projects still default to Jest) must replace the test and both
check commands together and use jest-junit. Prove the report once: break
one assertion and find that case as a failure in the fresh XML.
