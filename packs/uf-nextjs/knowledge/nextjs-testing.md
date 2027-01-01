---
type: Reference
title: "Next.js checks and reports"
topic: nextjs-testing
version: 3
tags: [nextjs, nextjs16, react, react19, testing, build]
---
# Next.js checks and reports

- A green `next build` says nothing about lint on Next.js 16; uf's lint
  runs `eslint .` directly, so keep eslint-config-next in the flat config.
- Cover async Server Component routes with Playwright against
  `next build && next start` (Context7: nextjs testing vitest). After a
  mutation check the value after client navigation and after a reload:
  the router cache and a fresh server read can disagree.
- Give Playwright's JUnit reporter a file other than the unit suite's
  `junit.xml`, or the second run overwrites the first, and check one known
  case from each suite in the collected reports.
