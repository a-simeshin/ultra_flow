---
type: Reference
title: "Flask routing"
topic: flask-routing
version: 2
tags: [flask, flask3, python, api, http]
---
# Flask routing

For a JSON API, register an app-level error handler for `HTTPException` that
returns the same error envelope as the views. Flask's default 404 and 405
bodies are HTML, and a blueprint error handler never sees routing 404s
because no blueprint owns an unknown URL. Keep the status code and headers
from the exception (405 carries `Allow`). The trade-off: this handler also
catches errors you did not raise, so it must not hide the original code.

Add one test that walks `app.url_map` and compares endpoints, methods and
paths with an expected list. It catches a blueprint that was never
registered, a duplicate prefix and trailing slash drift in a single place.
