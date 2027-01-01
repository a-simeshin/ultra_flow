---
type: Reference
title: "TypeScript toolchain and lint selection"
topic: typescript-patterns-layout
version: 1
tags: [typescript, typescript6, typescript7, build, config]
---
# TypeScript toolchain and lint selection

Keep the compiler, formatter and linter in the workspace that owns the code.
Use the package manager and lockfile already committed there. The npm defaults
assume a package lock and a test script that runs Vitest once. Approve any
missing dependency or configuration as a separate build change.

Run the local compiler with the project's tsconfig. Passing individual source
files to the compiler can lose project settings and miss errors in callers.
Keep type checking separate from test transpilation.

| Installed compiler | Lint route | What the project supplies |
| --- | --- | --- |
| TypeScript 6 | ESLint | ESLint configuration with typescript-eslint for TS and TSX |
| TypeScript 7 | Biome | The local @biomejs/biome package and the team's lint rules |

The native compiler alone does not provide the classic compiler API required
by typescript-eslint. The pack treats Biome warnings as failures. Review rule
coverage when switching, especially if the project relies on typed ESLint
rules. A team that maintains a separate TypeScript 6 installation for ESLint
can configure its own lint provider.

Use one formatter per path. Prettier is the default. When adopting Biome for
formatting, replace both the edit command and the Prettier validator.
Check the project's exact tool versions in Context7 before changing settings.
