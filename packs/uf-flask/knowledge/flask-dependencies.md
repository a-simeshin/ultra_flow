---
type: Reference
title: "Flask dependency injection"
topic: flask-dependencies
version: 1
tags: [flask, flask3, python, code]
---
# Flask dependency injection

Create extensions without binding them to an application at import time.
Initialize them in the factory after applying test or deployment settings.
Create two applications with different settings in a test to detect shared state.

Resolve request context in the view and pass concrete values into services.
A queued job should receive an identifier and open its own resources. Request
proxies become invalid once the request ends.
