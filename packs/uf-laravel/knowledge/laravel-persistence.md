---
type: Reference
title: "Eloquent and queued work"
topic: laravel-persistence
version: 1
tags: [laravel, laravel13, php, db, messaging]
---
# Eloquent and queued work

Scope Eloquent queries to the tenant before loading a record. Exercise list
endpoints with several parents to expose lazy loading. Load only the relations
needed for the response.

Dispatch jobs that consume a write after commit. Pass stable identifiers,
reload records in the worker and test duplicate delivery. A rolled-back
transaction should leave no work for the queue.
