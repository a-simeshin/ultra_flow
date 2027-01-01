---
type: Reference
title: "Protect the Express fallback route during upgrades"
topic: express-routing
version: 1
tags: [express, express5, typescript, http, integration, testing]
---
# Protect the Express fallback route during upgrades

In an Express service that also serves a single-page app, mount the API
router and its JSON 404 handler before the page fallback. Keep the listener
in the process entry point so tests can start the production app on an
ephemeral port. A missing API route that returns the app shell with status
200 can look healthy to a probe while every client fails to decode it.

Before changing a wildcard, send requests for the site root, a nested page,
a known API resource and a nonexistent API resource. Check the media type
and a small piece of the body alongside the status. Express 5 treats the
root differently from a nonempty wildcard match. A test that inspects the
router stack can still see the fallback even when it misses the home page.

Keep those four requests in the fast suite. For releases behind a proxy,
repeat them against the deployed prefix before shifting traffic. The extra
round trip buys coverage of path rewriting that an in-process test cannot
provide. For an API-only service, skip the page fallback and require a
structured 404 for every unknown path.

Checked 2027-01-01 against the [Express 5.1 rollout (2025)](https://expressjs.com/en/blog/2025-03-31-v5-1-latest-release),
the [Express 5 migration guide](https://expressjs.com/en/guide/migrating-5/)
and the [Express router tests](https://github.com/expressjs/express/blob/master/test/app.router.js).
