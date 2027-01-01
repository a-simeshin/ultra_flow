---
type: Reference
title: "Schema validators under a strict CSP"
topic: typescript-patterns-typing
version: 4
tags: [typescript, typescript6, typescript7, code, typing]
---
# Schema validators under a strict CSP

Parse untrusted input once with a Standard Schema library and infer the
type from the schema. Zod is the common default, Valibot when browser
bundle size matters, ArkType for validation speed.

Under a strict Content Security Policy, Zod 4 and ArkType report an eval
violation on every page unless `jitless` is set before the first schema
(Context7: zod compile CSP, arktype configuration). Do not add
`'unsafe-eval'` to silence it.
