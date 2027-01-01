---
type: Reference
title: "Next.js App Router"
topic: react-patterns-nextjs
version: 2
tags: [react, react19, nextjs, nextjs16, frontend, api]
---
# Next.js App Router

In a Next.js App Router screen, keep the data read and static markup on
the server. Give the interactive control a narrow client boundary. For
example, a favorite button needs the item ID and current selection. Passing
a complete account record to save a second query exposes every serialized
field to the browser. Review the props as a public response.

Move the boundary up when controls need to coordinate immediately, such as
a sortable grid with keyboard selection. The extra client code buys local
interaction without a server round trip. Keep server-rendered content as
children where possible so the grid need not import its entire subtree.

Recheck access beside the write, even if the server omitted the button.
Exercise the mutation with an item ID from a second account and verify
that the stored value is unchanged. Hiding a control only tests rendering.

Checked 2027-01-01 against [Next.js 16 (2025)](https://nextjs.org/blog/next-16),
[server and client boundaries](https://nextjs.org/docs/app/getting-started/server-and-client-components)
and [Next.js data security](https://nextjs.org/docs/app/guides/data-security).
