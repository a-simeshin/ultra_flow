---
type: Reference
title: "Flask dependency injection"
topic: flask-dependencies
version: 2
tags: [flask, flask3, python, code]
---
# Flask dependency injection

With the application factory, state belongs to the app, not the module. An
extension or helper that stores the app, or caches config in a module global,
works in production and breaks under tests with different settings. Catch it
cheaply: create two apps with different settings in one test and check that
each sees its own values.

Read `request`, `g` and `current_app` in the view and pass plain values into
services. Work that outlives the request (threads, Celery or RQ jobs,
streaming generators) must not capture these proxies: they point to nothing
once the request context is popped. Default to passing identifiers and having
the job open its own app context (the Celery task class from the Flask
pattern does this) and load what it needs. Wrapping a generator or thread to
copy the request context is the exception: it keeps the context, and any
session in it, alive for the whole stream.
