---
type: Reference
title: "TypeScript toolchain and lint selection"
topic: typescript-patterns-layout
version: 2
tags: [typescript, typescript6, typescript7, build, config]
---
# TypeScript toolchain and lint selection

Run the compiler the project installs, with the project's tsconfig, as its
own check. Passing single files loses project settings and misses errors in
callers. Bundlers and test runners (Vite, Vitest, esbuild, SWC) strip types
without checking them, so a green test run says nothing about types.

On TypeScript 7 the real decision is typed linting. TypeScript 7.0 shipped
without a compiler API, so typescript-eslint cannot load it. The default
today is to keep typed ESLint: install TypeScript 6 under the `typescript`
name for typescript-eslint and the native compiler under another name for
builds and type checks. It costs two compilers in the lockfile and a slower
lint run, and keeps every typed rule the team relies on. Native support for
the TypeScript 7.1 API exists in typescript-eslint as an experimental
backend since late December 2026; adopt it when it leaves experimental
status.

Two faster routes trade something away. Oxlint with tsgolint runs type-aware
rules on the native compiler and covers 59 of the 61 typescript-eslint typed
rules, but not ESLint plugins the project may use. Biome runs its own type
inference and covers far fewer typed rules. Before switching, list the typed
rules the project enables (no-floating-promises, no-misused-promises and
similar) and check each exists in the target tool.

Use one formatter per path, so two tools never rewrite the same file.
