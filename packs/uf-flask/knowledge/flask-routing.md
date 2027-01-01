---
type: Reference
title: "Flask routing"
topic: flask-routing
version: 1
tags: [flask, flask3, python, api, http]
---
# Flask routing

Group related views into a blueprint. Register blueprints in the application
factory after loading configuration. Keep endpoint names stable and build
internal links from them so a prefix change does not break redirects.

Check trailing slashes and unsupported methods through the registered routes.
Keep error formatting consistent for routing failures and view failures.
