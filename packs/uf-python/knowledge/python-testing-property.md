---
type: Reference
title: "Property-Based Testing (Hypothesis)"
topic: python-testing-property
version: 1
tags: [python, python312, testing]
---
# Part 7: Property-Based Testing (Hypothesis)

## 28. Why property-based

Hypothesis generates thousands of inputs, minimizes counterexamples and saves regressions in `.hypothesis/`. One property test can expose bugs missed by 50 examples.

**Use for:**
- Round-trip serialization (`from_json(to_json(x)) == x`)
- Idempotence (`f(f(x)) == f(x)`)
- Monotonicity (`a < b → f(a) <= f(b)`)
- Symmetry (`merge(a, b) == merge(b, a)`)
- Parsing (`parse(stringify(x)) == x`)
- Business invariants

```python
from hypothesis import given, strategies as st

# Round-trip
@given(st.decimals(min_value=0, max_value=Decimal("1_000_000"), places=2))
def test_money_serialization_round_trip(amount: Decimal) -> None:
    """Money → JSON → Money preserves the value."""
    money = Money(amount=amount, currency="USD")

    serialized = money.to_json()
    restored = Money.from_json(serialized)

    assert restored == money


# Idempotence
@given(st.text())
def test_normalize_email_is_idempotent(email: str) -> None:
    """normalize(normalize(x)) == normalize(x)."""
    once = normalize_email(email)
    twice = normalize_email(once)

    assert once == twice


# Invariant
@given(
    items=st.lists(
        st.builds(
            OrderItem,
            quantity=st.integers(min_value=1, max_value=100),
            price=st.decimals(min_value=Decimal("0.01"), max_value=Decimal("10000"), places=2),
        ),
        min_size=1,
        max_size=20,
    ),
)
def test_order_total_equals_sum_of_items(items: list[OrderItem]) -> None:
    """Total always equals the sum of quantity times price across items."""
    order = Order(items=items)

    expected = sum((item.price * item.quantity for item in items), Decimal("0"))
    assert order.calculate_total() == expected
```

## 29. Strategies: data generators

```python
from hypothesis import strategies as st

# Basics
st.integers(min_value=0, max_value=100)
st.floats(allow_nan=False, allow_infinity=False, min_value=0, max_value=1e9)
st.decimals(places=2)
st.text(min_size=1, max_size=100, alphabet=st.characters(min_codepoint=32, max_codepoint=126))
st.booleans()
st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31))
st.datetimes(timezones=st.just(timezone.utc))
st.uuids()
st.emails()
st.ip_addresses(v=4)
st.from_regex(r"^[A-Z]{3}-\d{4}$", fullmatch=True)

# Composition
st.lists(st.integers(), min_size=1, max_size=10)
st.dictionaries(keys=st.text(), values=st.integers(), min_size=1)
st.sets(st.integers())
st.tuples(st.text(), st.integers())

# st.builds: generation dataclass/Pydantic
order_strategy = st.builds(
    Order,
    customer_id=st.integers(min_value=1),
    items=st.lists(item_strategy, min_size=1, max_size=20),
)

# Custom composite strategies
@st.composite
def valid_email_strategy(draw):
    """Custom strategy for valid email."""
    local = draw(st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789", min_size=1, max_size=20))
    domain = draw(st.sampled_from(["example.com", "test.io", "domain.org"]))
    return f"{local}@{domain}"
```

## 30. Settings and regression cases

```python
from hypothesis import given, settings, example

@given(st.decimals(min_value=0, max_value=Decimal("1_000_000"), places=2))
@settings(max_examples=500, deadline=None)  # more examples without a deadline
@example(amount=Decimal("0"))                # always check zero
@example(amount=Decimal("0.01"))             # minimum value
@example(amount=Decimal("999999.99"))        # boundary
def test_money_serialization(amount: Decimal) -> None:
    money = Money(amount=amount, currency="USD")
    assert Money.from_json(money.to_json()) == money
```

Hypothesis **automatically saves** failures in `.hypothesis/examples/` and checks them first on the next run. Commit this directory.
