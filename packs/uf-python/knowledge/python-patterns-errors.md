---
type: Reference
title: "Error Handling"
topic: python-patterns-errors
version: 2
tags: [python, python312, errors]
---
# Error Handling

## One application error base with a stable code

Give the service one base exception, split it into domain errors (a business
rule said no) and infrastructure errors (a database, a network call or a file
failed), and give every error a stable machine-readable `code` plus the
structured context that explains it (entity, id). Clients, logs and alerts key
on the code, so the message text can change without breaking anyone.

Keep HTTP out of the domain: a domain error does not know its status code.
The transport layer maps codes to statuses in one place, one exception handler
for the whole app, so every endpoint returns the same error shape and a CLI or
worker can raise the same errors without pulling in the web framework. The
cost is one mapping table to maintain; an unmapped error falls back to 500,
which is the safe default.

```python
class AppError(Exception):
    code = "APP_ERROR"

    def __init__(self, message: str, **context: object) -> None:
        super().__init__(message)
        self.context = context


class DomainError(AppError):
    code = "DOMAIN_ERROR"


class InfrastructureError(AppError):
    code = "INFRASTRUCTURE_ERROR"


class NotFoundError(DomainError):
    code = "NOT_FOUND"


class ConflictError(DomainError):
    code = "CONFLICT"


# Transport layer: the only place that knows HTTP.
STATUS_BY_CODE = {"NOT_FOUND": 404, "CONFLICT": 409, "DOMAIN_ERROR": 422}


def to_response(exc: AppError) -> tuple[int, dict[str, object]]:
    status = STATUS_BY_CODE.get(exc.code, 500)
    return status, {"code": exc.code, "message": str(exc), **exc.context}


assert to_response(NotFoundError("user not found", entity="User", id=42)) == (
    404,
    {"code": "NOT_FOUND", "message": "user not found", "entity": "User", "id": 42},
)
assert to_response(InfrastructureError("db down"))[0] == 500
```

In FastAPI, register `to_response` once with `app.exception_handler(AppError)`;
in a worker, log the same code. Do not raise `HTTPException` from services.

## Chain, do not swallow: let Ruff enforce it

When translating a library error into an `AppError`, raise it `from exc` so
the original traceback survives; use `from None` only to hide a detail on
purpose (for example, why a token failed). Bare `except:`, silent
`except Exception: pass`, missing `from` and `assert` for runtime checks
(stripped by `python -O`) are caught mechanically by the pack's Ruff set
(`E722`, `BLE001`, `S110`, `B904`, `S101`, the `TRY` family), so treat a Ruff
finding there as a bug rather than a style nit.

Collect field validation errors with Pydantic at the boundary (one
`ValidationError` with a list of errors), not with `ExceptionGroup`:
exception groups exist for several concurrent failures, such as the tasks of
a `TaskGroup`.
