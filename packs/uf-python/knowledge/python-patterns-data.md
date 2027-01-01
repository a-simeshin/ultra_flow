---
type: Reference
title: "Data Modeling"
topic: python-patterns-data
version: 1
tags: [python, python312, code, data]
---
# Part 3: Data Modeling

## 11. Immutable by default

Set `frozen=True, slots=True, kw_only=True` on all data containers. This is Java `record`.

```python
# BAD: Mutable, positional arguments, no slots
@dataclass
class Money:
    amount: Decimal
    currency: str
    # Allows mutation, extra attributes and positional mistakes

money = Money(Decimal("100"), "USD")
money.amount = Decimal("999")  # ❌ Silent mutation


# GOOD: Fully protected dataclass
@dataclass(frozen=True, slots=True, kw_only=True)
class Money:
    """Money: immutable value object."""
    amount: Decimal
    currency: str

money = Money(amount=Decimal("100"), currency="USD")  # explicit names
money.amount = Decimal("999")  # ❌ FrozenInstanceError
money.extra = "foo"            # ❌ AttributeError (slots blocks extra)
```

**What each flag does:**
- `frozen=True`: immutability and hashing, similar to Java `final` fields.
- `slots=True`: fixed schema, about 30% memory savings, prevents extra attributes.
- `kw_only=True`: requires named arguments to avoid long positional lists.

## 12. dataclass vs Pydantic vs NamedTuple

| Type | When to use |
|---|---|
| **`@dataclass`** | Internal value objects and DTOs between layers, domain entities |
| **Pydantic BaseModel** | System boundaries such as HTTP requests and responses, JSON and queues |
| **`NamedTuple`** | Lightweight immutable tuples (points, coordinates, pairs) |
| **`TypedDict`** | JSON shape without runtime validation (e.g. a response from API) |

```python
# === dataclass: domain layer ===
@dataclass(frozen=True, slots=True, kw_only=True)
class OrderCalculation:
    """Calculated order cost."""
    subtotal: Decimal
    tax: Decimal
    total: Decimal

# === Pydantic: API boundary ===
from pydantic import BaseModel, Field

class OrderResponse(BaseModel):
    """HTTP-order creation response."""
    id: int
    total: Decimal = Field(..., gt=0)
    created_at: datetime

# === NamedTuple: lightweight tuples ===
class Point(NamedTuple):
    x: float
    y: float

# === TypedDict: shape for unvalidated data ===
class GitHubUser(TypedDict):
    login: str
    id: int
    avatar_url: str
```

## 13. Enum: avoid magic strings

```python
# BAD: Magic strings turn typos into runtime bugs
def set_status(order: Order, status: str) -> None:
    order.status = status  # "active"? "Active"? "ACTIVE"?

set_status(order, "actve")  # Typo goes unnoticed until a later failure


# GOOD: StrEnum (Python 3.11+): serializes as a string automatically
from enum import StrEnum, IntEnum, auto

class OrderStatus(StrEnum):
    """Order lifecycle states."""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"

def set_status(order: Order, status: OrderStatus) -> None:
    order.status = status

set_status(order, OrderStatus.CONFIRMED)
print(OrderStatus.CONFIRMED)         # "confirmed"
json.dumps({"s": OrderStatus.CONFIRMED})  # {"s": "confirmed"}


# IntEnum: for numeric constants
class Priority(IntEnum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
```

**When to use `Literal` versus `Enum`:**
- `Enum`: behavior, methods, iteration or identity matter.
- `Literal["a", "b"]`: lightweight set of options without methods, purely type-level.
