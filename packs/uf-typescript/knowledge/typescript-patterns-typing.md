---
type: Reference
title: "Type boundaries and exhaustive outcomes"
topic: typescript-patterns-typing
version: 2
tags: [typescript, typescript6, typescript7, code, typing]
---
# Type boundaries and exhaustive outcomes

Types vanish at runtime, so data that crosses a trust boundary (HTTP
responses, request bodies, environment variables, storage, model output) is
`unknown` until parsed. Parse it once, where it enters, with a schema
library that implements Standard Schema and infer the static type from the
schema, so the type and the check cannot drift. Zod is the common default;
Valibot when bundle size matters in the browser or at the edge; ArkType for
speed, though it builds validators with `new Function`, which a strict
Content Security Policy blocks. Do not re-validate values that never left
typed code. A hand-written type guard is enough for a small internal shape,
but nothing keeps it in sync with the type.

Model operations with several outcomes as a discriminated union and end
each switch with a `satisfies never` (or an `assertNever` helper) on the
remaining value. Adding a case then breaks every caller that does not
handle it, at compile time instead of in production.

Keep suppressions narrow. For a negative type test, use `@ts-expect-error`
rather than `@ts-ignore`: when the error disappears, the directive itself
fails and the test catches the change.
