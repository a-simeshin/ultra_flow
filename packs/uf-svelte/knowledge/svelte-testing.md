---
type: Reference
title: "Choosing a regression test for a Svelte 5 rendering bug"
topic: svelte-testing
version: 2
tags: [svelte, svelte5, typescript, testing]
---
# Choosing a regression test for a Svelte 5 rendering bug

Pick the test boundary by where the wrong value first appears:

- Wrong in the server HTML: two overlapping authenticated requests to one
  running server, asserting each sees its own data and not the other's.
  Rendering a component twice in isolation misses shared module state.
- Right at first, stale after navigation: Playwright through a real link
  with the layout kept mounted. A reload recreates the layout and hides a
  value captured only at initialization.
- One component's binding: a small parent in Vitest Browser Mode with
  vitest-browser-svelte, which the Svelte community now prefers over
  jsdom with @testing-library/svelte for runes and snippets. It skips
  routing and hydration.
