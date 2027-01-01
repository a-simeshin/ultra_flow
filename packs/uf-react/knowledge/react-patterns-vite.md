---
type: Reference
title: "Vite and React Router"
topic: react-patterns-vite
version: 2
tags: [react, react19, frontend, build, testing]
---
# Vite and React Router

For a Vite SPA, put shareable filters and pagination in the URL. Start
route-critical reads in a React Router loader so a slow code split does
not postpone the first request until a component mounts. A loader alone
usually suffices for data used by one route. When several routes reuse
the same records, let the loader warm TanStack Query and let the view
read the same query key. Include the tenant and filters in that key.
The cache saves repeated reads at the cost of explicit invalidation on
writes and isolation when the account changes.

Use Vitest to reproduce a slow first search followed by a fast second
one. Resolve the first request last and assert that the second result
stays visible. Cover Back and reload in a browser against the built app.
Reloading a nested URL also tests the host's fallback to the SPA entry
point, which an in-memory router bypasses.

Run ESLint with the Hooks rules and check types separately from bundling.
For a Vite template with project references, check the referenced projects
with a TypeScript build. A no-emit check on an empty root project can
miss the application entirely. Verify the production bundle before release.

Checked 2027-01-01 against [React's 2025 migration guidance](https://react.dev/blog/2025/02/14/sunsetting-create-react-app),
[React SPA architecture](https://react.dev/learn/build-a-react-app-from-scratch),
[TanStack Query with React Router](https://github.com/TanStack/query/tree/main/examples/react/contacts-react-router),
[the Vite React template](https://github.com/vitejs/vite/blob/main/packages/create-vite/template-react-ts/package.json)
and [Vitest 4 (2025)](https://vitest.dev/blog/vitest-4).
