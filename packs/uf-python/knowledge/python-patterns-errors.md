---
type: Reference
title: "Errors and Logging"
topic: python-patterns-errors
version: 4
tags: [python, python312, errors, logging]
---
# Errors and Logging

## One application error base with a stable code

Give the service one base exception, split into domain errors (a business
rule said no) and infrastructure errors, each with a stable machine-readable
`code` and structured context (entity, id). Clients, logs and alerts key on
the code, so messages can change freely. Keep HTTP out of the domain: one
exception handler maps codes to statuses, so every endpoint returns the same
error shape and a CLI or worker raises the same errors without the web
framework. The cost is one mapping table; an unmapped code falls back to
500. Do not raise `HTTPException` from services.

## Ruff already enforces the rest

Bare `except:`, blind `except Exception`, `try`/`except`/`pass`, a missing
`raise ... from` and `assert` for runtime checks are caught by the pack's
Ruff set (`E722`, `BLE001`, `S110`, `B904`, `S101`, `TRY`), and f-strings in
stdlib logging calls by `G004`. Treat these findings as bugs.

## Log events, not sentences

With structlog, the event is a stable snake_case name (`payment_completed`)
and the data goes in key-value fields, so dashboards and alerts match on the
name. Never bind secrets or tokens to the request context, since every later
line carries them. Output setup: Context7: structlog logging best practices.
