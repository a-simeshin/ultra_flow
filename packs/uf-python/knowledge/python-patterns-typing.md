---
type: Reference
title: "Type System"
topic: python-patterns-typing
version: 1
tags: [python, python312, code, typing]
---
# Part 2: Type System

Type hints define a contract. In CI, `pyright --strict` works like `javac -Werror`.

## 5. Type Hints Everywhere

Annotate all functions, module variables, parameters and return types without exception.

```python
# BAD: Missing types hide the contract
def process_order(order, items):
    total = 0
    for item in items:
        total += item["price"] * item["qty"]
    return {"order_id": order["id"], "total": total}


# GOOD: Explicit types
from decimal import Decimal

def process_order(order: Order, items: list[OrderItem]) -> OrderResult:
    total: Decimal = sum(
        (item.price * item.quantity for item in items),
        start=Decimal("0"),  # IMPORTANT without start, int 0 causes TypeError on Decimal
    )
    return OrderResult(order_id=order.id, total=total)
```

**Rules:**
```python
from __future__ import annotations  # defer type evaluation in every file

# Collections use built-in generic (Python 3.9+)
names: list[str] = []
config: dict[str, int] = {}
unique_ids: set[int] = set()

# Optional: via union (PEP 604, Python 3.10+)
description: str | None = None

# Callable
handler: Callable[[Request], Response]

# ALWAYS declare the return type (including None)
def get_name() -> str: ...
def save(item: Item) -> None: ...
async def fetch(url: str) -> bytes: ...
```

## 6. Avoid Any in production code

`Any` disables type checking. If unavoidable, use `# type: ignore[reason]` with an explanation.

```python
# BAD: Any weakens the contract
def parse(data: Any) -> dict[str, Any]:
    return json.loads(data)

# GOOD: Concrete types or TypedDict
def parse(data: bytes) -> UserPayload:
    raw: dict[str, object] = json.loads(data)
    return UserPayload.model_validate(raw)
```

## 7. Self, override, Final, Literal, NewType

The modern Python type system is Java `final`, `@Override`, sealed types, type-safe IDs.

```python
from typing import Final, Literal, NewType, Self, override

# === Final: Java `final` for attributes and constants ===
class Config:
    """Application config with immutable fields after init."""
    api_url: Final[str]
    timeout_seconds: Final[int]

    def __init__(self, api_url: str, timeout: int) -> None:
        self.api_url = api_url
        self.timeout_seconds = timeout

MAX_RETRY_ATTEMPTS: Final = 3  # type inferred as Literal[3]

# === Self: for fluent APIs and factory methods (PEP 673, 3.11+) ===
class QueryBuilder:
    """Fluent SQL builder."""
    def __init__(self) -> None:
        self._where: list[str] = []

    def where(self, condition: str) -> Self:  # returns the correct subclass
        self._where.append(condition)
        return self

    @classmethod
    def for_table(cls, table: str) -> Self:
        return cls()

# === @override: Java @Override (PEP 698, 3.12+) ===
class BaseRepository:
    def find_by_id(self, entity_id: int) -> object | None: ...

class UserRepository(BaseRepository):
    @override
    def find_by_id(self, entity_id: int) -> User | None:
        # the checker verifies the method exists on the parent
        ...

# === Literal: type-safe string constants ===
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

def set_level(level: LogLevel) -> None:  # mypy/pyright catches typos
    ...

set_level("INFO")     # OK
set_level("invalid")  # ❌ type error

# === NewType: type-safe ID types instead of plain int ===
UserId = NewType("UserId", int)
OrderId = NewType("OrderId", int)

def transfer(from_user: UserId, to_user: UserId, order: OrderId) -> None: ...

user_id = UserId(42)
order_id = OrderId(100)
transfer(user_id, order_id, user_id)  # ❌ type error: OrderId passed instead of UserId
```

## 8. Protocol: structural typing

`Protocol` (PEP 544) = Java interface without explicit `implements`. Any class with a matching signature qualifies.

```python
from typing import Protocol, runtime_checkable

class NotificationSender(Protocol):
    """Notification contract."""
    def send(self, recipient: str, message: str) -> bool: ...


# Any class with a matching method implements the protocol
class EmailSender:
    """Send email via SMTP."""
    def send(self, recipient: str, message: str) -> bool:
        return True

class SmsSender:
    """Send SMS through a gateway."""
    def send(self, recipient: str, message: str) -> bool:
        return True


def notify(sender: NotificationSender, recipient: str, message: str) -> bool:
    """Accepts any class implementing Protocol."""
    return sender.send(recipient, message)


notify(EmailSender(), "user@test.com", "Hello")  # OK
notify(SmsSender(), "+79001234567", "Hello")     # OK
```

**ABC vs Protocol:**

```python
# Protocol: duck typing with type checking (for DI)
class Repository(Protocol):
    def find_by_id(self, entity_id: int) -> Entity | None: ...
    def save(self, entity: Entity) -> Entity: ...

# ABC: for shared logic (template method)
from abc import ABC, abstractmethod

class BaseRepository[E: Entity](ABC):
    """Base repository with shared logic."""

    @abstractmethod
    def find_by_id(self, entity_id: int) -> E | None: ...

    @abstractmethod
    def save(self, entity: E) -> E: ...

    def find_or_raise(self, entity_id: int) -> E:
        """Shared implementation to find or raise NotFoundError."""
        result = self.find_by_id(entity_id)
        if result is None:
            raise NotFoundError(self.__class__.__name__, entity_id)
        return result
```

## 9. assert_never: exhaustive checks

`typing.assert_never` = Java `sealed switch` exhaustiveness check. Pyright flags missing cases.

```python
from typing import assert_never, Literal

OrderStatus = Literal["pending", "shipped", "delivered", "cancelled"]

def describe_status(status: OrderStatus) -> str:
    """Pyright checks that all values are covered."""
    match status:
        case "pending":
            return "Pending"
        case "shipped":
            return "Shipped"
        case "delivered":
            return "Delivered"
        case "cancelled":
            return "Cancelled"
        case _:
            assert_never(status)  # ❌ the type checker flags missing cases


# Similarly for discriminated unions
@dataclass(frozen=True, slots=True)
class Success:
    kind: Literal["success"] = "success"
    value: int

@dataclass(frozen=True, slots=True)
class Failure:
    kind: Literal["failure"] = "failure"
    error: str

Result = Success | Failure

def handle(result: Result) -> str:
    match result:
        case Success(value=v):
            return f"Got {v}"
        case Failure(error=e):
            return f"Error: {e}"
        case _:
            assert_never(result)  # exhaustive check
```

## 10. TYPE_CHECKING to break circular imports

```python
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Import needed only for type checking, outside runtime
    from myservice.domain.user import User
    from myservice.domain.order import Order

class OrderService:
    def for_user(self, user: User) -> list[Order]:  # types as strings until runtime
        ...
```
