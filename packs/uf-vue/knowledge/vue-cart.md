---
type: Reference
title: "Keep a Vue cart consistent across Nuxt hydration"
topic: vue-cart
version: 1
tags: [vue, vue3, nuxt, nuxt4, typescript, frontend, testing]
---
# Keep a Vue cart consistent across Nuxt hydration

Let the cart page own the current order. Pass a line item its quantity and
price and have it emit a requested change. Extract a composable when a
second view needs the same pending, retry and rollback behavior. A shared
Pinia store makes sense when edits must survive route changes, but adds a
reset obligation at sign-out. Never keep a mutable customer cart in a
server module singleton.

In Nuxt, give the page one owner for the initial read and reuse its server
payload during hydration. Include the order identity and currency in the
data key when they change the response. A key per component duplicates
work, while a single cart key can show yesterday's total after a currency
switch. Keep writes in explicit user actions so rendering cannot submit
an order twice.

Mount the real line item in a parent with Vue Test Utils and Vitest. Change
the quantity and reject the update. Check that the old total returns, the
error is visible and retry emits exactly one request. A shallow stub can
hide a broken event name. Pair this test with vue-tsc and ESLint on the
single-file component so an unused branch with an invalid binding still
fails verification.

Before release, load a deep link against the production Nuxt server in two
isolated browser sessions with different carts. Check the initial HTML,
then the hydrated totals and the network log for a duplicate read. This
costs more than a mounted test, so reserve it for request isolation and
hydration. A client-only mount cannot observe either failure.

Checked 2027-01-01 against the [Nuxt 4 release (2025)](https://nuxt.com/blog/v4),
[Nuxt data fetching](https://nuxt.com/docs/4.x/getting-started/data-fetching),
[hydration guidance](https://nuxt.com/docs/4.x/guide/best-practices/hydration),
[Vue testing](https://vuejs.org/guide/scaling-up/testing.html),
[SSR state isolation](https://vuejs.org/guide/scaling-up/ssr.html)
and [Vue type checking](https://vuejs.org/guide/typescript/overview.html).
