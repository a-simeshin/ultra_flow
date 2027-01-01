---
type: Reference
title: "Functional Idioms"
topic: python-patterns-idiom
version: 1
tags: [python, python312, code]
---
# Part 7: Functional Idioms

## 23. Comprehensions: readable and flat

Use one level. Split nested comprehensions into functions.

```python
# BAD: Unreadable nested comprehension
result = [
    transform(item)
    for group in data
    if group.is_active
    for item in group.items
    if item.price > 0 and item.category in allowed_categories
]


# GOOD: Break into steps
def is_eligible(item: Item, allowed: set[str]) -> bool:
    """Check whether the product matches price and category criteria."""
    return item.price > 0 and item.category in allowed

active_items: list[Item] = [
    item
    for group in data if group.is_active
    for item in group.items
]

result: list[TransformedItem] = [
    transform(item)
    for item in active_items
    if is_eligible(item, allowed_categories)
]
```

```python
# dict / set comprehensions
users_by_id: dict[int, User] = {user.id: user for user in users}
unique_emails: set[str] = {user.email.lower() for user in users}

# generator expression: for large collections (avoids materializing a list)
total = sum(item.price for item in items)
```

## 24. match/case: pattern matching

Python 3.10+ pattern matching: more expressive than Java switch for recursive structures.

```python
# Simple literal match
def http_status_message(code: int) -> str:
    match code:
        case 200 | 201 | 204:
            return "Success"
        case 400 | 422:
            return "Bad Request"
        case 401 | 403:
            return "Unauthorized"
        case 404:
            return "Not Found"
        case 500 | 502 | 503:
            return "Server Error"
        case _:
            return f"Unknown status: {code}"


# Pattern matching on structures: destructuring
@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float

@dataclass(frozen=True, slots=True)
class Circle:
    center: Point
    radius: float

@dataclass(frozen=True, slots=True)
class Rectangle:
    top_left: Point
    bottom_right: Point

Shape = Circle | Rectangle

def area(shape: Shape) -> float:
    match shape:
        case Circle(radius=r):
            return 3.14159 * r * r
        case Rectangle(top_left=Point(x=x1, y=y1), bottom_right=Point(x=x2, y=y2)):
            return abs(x2 - x1) * abs(y2 - y1)
        case _:
            assert_never(shape)


# Pattern matching on dictionaries (for JSON parsing)
def parse_event(event: dict[str, object]) -> Event:
    match event:
        case {"type": "user_created", "id": int(uid), "name": str(name)}:
            return UserCreated(user_id=uid, name=name)
        case {"type": "order_placed", "order_id": int(oid), "items": list(items)}:
            return OrderPlaced(order_id=oid, items=items)
        case {"type": event_type}:
            raise ValueError(f"Unknown event type: {event_type}")
        case _:
            raise ValueError("Invalid event format")
```

## 25. functools: caching and multiple dispatch

```python
from functools import cache, lru_cache, cached_property, singledispatch

# === @cache: unbounded, for pure functions ===
@cache
def fibonacci(n: int) -> int:
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)

# === @lru_cache(maxsize=N): bounded memory ===
@lru_cache(maxsize=1024)
def get_user_settings(user_id: int) -> UserSettings:
    """Cache up to 1,024 users."""
    return db.fetch_settings(user_id)

# === @cached_property: per-instance cache ===
class Order:
    """Order. Compute items_count once."""
    def __init__(self, items: list[OrderItem]) -> None:
        self.items = items

    @cached_property
    def items_count(self) -> int:
        """Cache this expensive calculation on the instance."""
        return sum(item.quantity for item in self.items)

# === @singledispatch: multimethods (like @overload in Java) ===
@singledispatch
def serialize(value: object) -> str:
    raise NotImplementedError(f"Cannot serialize {type(value).__name__}")

@serialize.register
def _(value: int) -> str:
    return str(value)

@serialize.register
def _(value: datetime) -> str:
    return value.isoformat()

@serialize.register
def _(value: Decimal) -> str:
    return f"{value:.2f}"
```

## 26. Async/Await: only for I/O

`async` for actual I/O. For CPU-bound work use `concurrent.futures.ProcessPoolExecutor`).

```python
# BAD: async without a reason adds overhead
async def calculate_tax(amount: Decimal) -> Decimal:
    return amount * Decimal("0.20")  # Pure calculation needs no async


# GOOD: async for actual I/O
async def fetch_user(user_id: int, session: AsyncSession) -> User | None:
    """Load a user from the database."""
    result = await session.execute(
        select(UserModel).where(UserModel.id == user_id)
    )
    return result.scalar_one_or_none()


# GOOD: sync for calculations
def calculate_tax(amount: Decimal) -> Decimal:
    """Calculate tax with a pure function without I/O."""
    return amount * Decimal("0.20")
```

**Concurrent I/O: gather/TaskGroup:**
```python
# BAD: Sequential requests (slow)
async def get_dashboard(user_id: int) -> Dashboard:
    user = await fetch_user(user_id)
    orders = await fetch_orders(user_id)    # Waits user!
    balance = await fetch_balance(user_id)  # Waits orders!


# GOOD: asyncio.gather: concurrently
async def get_dashboard(user_id: int) -> Dashboard:
    user, orders, balance = await asyncio.gather(
        fetch_user(user_id),
        fetch_orders(user_id),
        fetch_balance(user_id),
    )
    return Dashboard(user=user, orders=orders, balance=balance)


# GOOD: TaskGroup (Python 3.11+): structured concurrency
async def get_dashboard(user_id: int) -> Dashboard:
    async with asyncio.TaskGroup() as tg:
        user_task = tg.create_task(fetch_user(user_id))
        orders_task = tg.create_task(fetch_orders(user_id))
        balance_task = tg.create_task(fetch_balance(user_id))
    # Failure of any task automatically cancels the rest
    return Dashboard(
        user=user_task.result(),
        orders=orders_task.result(),
        balance=balance_task.result(),
    )
```
