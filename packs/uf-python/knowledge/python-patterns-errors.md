---
type: Reference
title: "Error Handling"
topic: python-patterns-errors
version: 1
tags: [python, python312, errors]
---
# Part 4: Error Handling

## 14. Custom Exception Hierarchy

Use a Java-style exception hierarchy with an application base class and domain subclasses.

```python
# BAD: Bare exceptions without context
def get_user(user_id: int):
    user = db.find(user_id)
    if not user:
        raise Exception("not found")  # Which user? How should we respond?


# GOOD: Hierarchy with context
class AppError(Exception):
    """Base application exception. Never inherit directly from BaseException."""

    def __init__(self, message: str, code: str = "UNKNOWN") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


class DomainError(AppError):
    """Business rule errors (distinct from technical errors)."""


class InfrastructureError(AppError):
    """Infrastructure errors (database, network, files)."""


class NotFoundError(DomainError):
    """Entity not found."""

    def __init__(self, entity: str, entity_id: str | int) -> None:
        super().__init__(
            message=f"{entity} with id={entity_id} not found",
            code="NOT_FOUND",
        )
        self.entity = entity
        self.entity_id = entity_id


class ValidationError(DomainError):
    """Input validation error."""

    def __init__(self, field: str, reason: str) -> None:
        super().__init__(
            message=f"Field '{field}': {reason}",
            code="VALIDATION_ERROR",
        )
        self.field = field
        self.reason = reason


# Informative usage
def get_user(user_id: int) -> User:
    user = db.find(user_id)
    if user is None:
        raise NotFoundError("User", user_id)
    return user
```

## 15. raise from: preserve the cause

Always use `raise X from original` to preserve the chain, as in Java `caused by`.

```python
# BAD: Lose the original error
def fetch_user(user_id: int) -> User:
    try:
        return db.find_by_id(user_id)
    except SQLAlchemyError:
        raise InfrastructureError("DB error")  # ❌ lost stack trace


# GOOD: from preserves the cause
def fetch_user(user_id: int) -> User:
    try:
        return db.find_by_id(user_id)
    except SQLAlchemyError as exc:
        raise InfrastructureError("DB error") from exc  # ✅ full chain


# GOOD: from None: to deliberately hide details (security or abstraction)
def authenticate(token: str) -> User:
    try:
        return decode_jwt(token)
    except (jwt.InvalidSignatureError, jwt.ExpiredSignatureError) as exc:
        # hide the precise reason the token is invalid
        raise AuthError("Invalid credentials") from None
```

## 16. ExceptionGroup: multiple errors at once

Python 3.11+: raise several errors together (e.g. all validation errors).

```python
def validate_order(order: OrderInput) -> None:
    """Collect ALL validation errors before raising."""
    errors: list[ValidationError] = []

    if not order.customer_id:
        errors.append(ValidationError("customer_id", "required field"))
    if order.total < 0:
        errors.append(ValidationError("total", "cannot be negative"))
    if not order.items:
        errors.append(ValidationError("items", "at least one item"))

    if errors:
        raise ExceptionGroup("Order validation errors", errors)


# Handle with except*
try:
    validate_order(order)
except* ValidationError as eg:
    for err in eg.exceptions:
        logger.warning("validation_failed", field=err.field, reason=err.reason)
```

## 17. Avoid empty `except:` or `except Exception:` handlers

```python
# BAD: Swallows everything, including SystemExit, KeyboardInterrupt
try:
    do_work()
except:
    pass  # ❌ hides bugs indefinitely


# BAD: Swallows Exception without logging
try:
    do_work()
except Exception:
    pass  # ❌ silent failure is worse than a crash


# GOOD: Log and rethrow or handle deliberately
try:
    do_work()
except SpecificError as exc:
    logger.exception("operation_failed", operation="do_work")
    raise  # rethrow

# GOOD: Only when recovery is possible
try:
    cache.set(key, value)
except CacheError as exc:
    # cache unavailable, log and continue without it
    logger.warning("cache_unavailable", error=str(exc))
```

## 18. Avoid bare assertions in production

`assert` is disabled by `python -O`. Check invariants with `raise`.

```python
# BAD: assert in production code
def withdraw(account: Account, amount: Decimal) -> None:
    assert amount > 0, "amount must be positive"  # ❌ disappears under -O
    account.balance -= amount


# GOOD: explicit exception
def withdraw(account: Account, amount: Decimal) -> None:
    if amount <= 0:
        raise ValidationError("amount", "must be positive")
    account.balance -= amount
```

`assert` OK **only** in tests and for type narrowing inside functions.
