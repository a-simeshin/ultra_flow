---
type: Reference
title: "Verify App Router changes against the production build"
topic: nextjs-testing
version: 1
tags: [nextjs, nextjs16, react, react19, testing, build]
---
# Verify App Router changes against the production build

Use Vitest for synchronous components and isolated decisions. For an async
Server Component, exercise the route with Playwright against the production
build. A mocked router can prove a callback ran while missing a redirect
to the wrong tenant or stale data after a Server Action.

For a mutation, open the detail page directly, make the change, navigate
back to the list and reload. Check the updated value after each transition.
Client navigation and a fresh server read can disagree when invalidation
is incomplete. Give each parallel test its own record. Keep the browser
suite small by testing validation permutations below the route.

Run ESLint with eslint-config-next explicitly before shipping. Next.js 16
removed `next lint` and the build no longer runs lint. Inspect a native
image warning in context, especially when an external CDN owns resizing.

The default check expects a Vitest test script. For a Jest project, replace
the test and both check commands together and use jest-junit. Keep Playwright
in the release run with a separate JUnit file. Verify a known case from
each suite in the collected reports. Sharing one filename can silently
erase the first suite when the second writes its results.

Checked 2027-01-01 against [Next.js 16 (2025)](https://nextjs.org/blog/next-16),
[Next.js linting](https://nextjs.org/docs/app/api-reference/config/eslint),
[Vitest limitations](https://nextjs.org/docs/app/guides/testing/vitest),
[production browser tests](https://nextjs.org/docs/app/guides/testing/playwright),
[Playwright reporting](https://playwright.dev/docs/test-reporters),
[Vitest reporting](https://vitest.dev/guide/reporters) and
[jest-junit](https://github.com/jest-community/jest-junit).
