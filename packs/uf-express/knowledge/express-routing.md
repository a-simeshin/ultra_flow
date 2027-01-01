---
type: Reference
title: "Protect the Express fallback route during upgrades"
topic: express-routing
version: 3
tags: [express, express5, typescript, http, integration, testing]
---
# Protect the Express fallback route during upgrades

In a service that also serves a single-page app, mount the API router and
its JSON 404 before the page fallback. Otherwise a missing API route
returns the app shell with status 200, which passes a health probe while
every client fails to decode it.

Express 5 wildcard syntax changes what the fallback matches, including the
root (Context7: express migrating to 5, path syntax), and upgrade tools
leave the pattern unchanged. Before changing a wildcard, request the root, a
nested page, a known API resource and an unknown API path, and check status,
media type and a piece of the body. Inspecting `app.router.stack` (the pack
flags it) can still show the fallback while the home page 404s.
