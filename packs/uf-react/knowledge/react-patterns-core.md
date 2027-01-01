---
type: Reference
title: "React forms and route data"
topic: react-patterns-core
version: 4
tags: [react, react19, code, frontend]
---
# React forms and route data

**Server data in a form.** React Hook Form's `values` prop resets the form
whenever the object changes, replacing what the user typed. TanStack Query
refetches on window focus by default; when the record changed on the server
(another edit, a fresh timestamp) the new object wipes the draft the moment
the user tabs back. Pick one: pass `resetOptions: { keepDirtyValues: true }`,
set `staleTime: Infinity` on that query when one person edits the record,
or copy the data once with `defaultValues` in a child mounted after loading.
The last two give up background updates, so a collaborative form needs a
conflict state.

**Loader or query.** In a Vite SPA with React Router, start route-critical
reads in the loader so a lazy route chunk does not delay the request. A
loader alone is enough for data one route uses. When several routes reuse
the records, have the loader fill the cache (`queryClient.query`, which
replaces the deprecated `ensureQueryData`) and the view read the same query
options object; nothing warns when the two drift apart, and the cache then
needs explicit invalidation on writes and on account change.

For the typecheck trap in the Vite template, see the uf-typescript pack.
