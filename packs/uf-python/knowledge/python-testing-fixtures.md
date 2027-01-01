---
type: Reference
title: "Fixtures"
topic: python-testing-fixtures
version: 1
tags: [python, python312, testing]
---
# Part 3: Fixtures

## 9. Fixture Scopes: performance

Choose scope for speed. Create expensive resources **once**.

```python
# BAD: Recreate an expensive fixture for each test (10 minutes instead of 30 seconds)
@pytest.fixture
def db_engine():
    engine = create_engine(TEST_DB_URL)  # 500ms each time × 1,000 tests!
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


# GOOD: Session-scoped expensive resource with transaction isolation
@pytest.fixture(scope="session")
def db_engine():
    """One database engine per test session."""
    engine = create_engine(TEST_DB_URL)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db_session(db_engine) -> Iterator[Session]:
    """New database session per test with transaction rollback."""
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")

    yield session

    session.close()
    transaction.rollback()  # Isolation between tests
    connection.close()
```

**Scope reference:**

| Scope | When |
|---|---|
| `session` | Once per pytest run. Docker containers and database engines. |
| `module` | Once per test file. File-specific test data. |
| `class` | Once per test class. Rarely needed. |
| `function` | Per test (default). Database sessions, mocks and mutable data. |

## 10. Async Fixtures

```python
# pytest-asyncio with asyncio_mode="auto", async fixtures work without a decorator

@pytest.fixture
async def async_session(async_engine) -> AsyncIterator[AsyncSession]:
    """Async database session with rollback."""
    async with async_engine.connect() as connection:
        async with connection.begin() as transaction:
            session = AsyncSession(
                bind=connection,
                join_transaction_mode="create_savepoint",
                expire_on_commit=False,
            )
            try:
                yield session
            finally:
                await session.close()
                await transaction.rollback()


@pytest.fixture
async def populated_db(async_session: AsyncSession) -> AsyncSession:
    """database with test data."""
    users = [
        UserModel(name=f"User {i}", email=f"user{i}@test.com")
        for i in range(1, 6)
    ]
    async_session.add_all(users)
    await async_session.commit()
    return async_session
```

## 11. Factory Fixtures

Use factories to cover multiple combinations with one fixture.

```python
# BAD: One fixture per case means 20 fixtures for 20 combinations
@pytest.fixture
def active_user():
    return User(name="Ivan", status="active")

@pytest.fixture
def inactive_user():
    return User(name="Petr", status="inactive")

@pytest.fixture
def admin_user():
    return User(name="Admin", status="active", role="admin")
# ... 17 more fixtures


# GOOD: Compact, flexible factory fixture
from collections.abc import Callable

@pytest.fixture
def make_user() -> Callable[..., User]:
    """User factory with defaults."""
    counter = 0

    def _make_user(
        *,
        name: str = "Test User",
        email: str | None = None,
        status: UserStatus = UserStatus.ACTIVE,
        role: UserRole = UserRole.USER,
    ) -> User:
        nonlocal counter
        counter += 1
        return User(
            id=counter,
            name=name,
            email=email or f"user{counter}@test.com",
            status=status,
            role=role,
        )

    return _make_user


# Compact usage
def test_admin_can_delete_user(make_user) -> None:
    admin = make_user(role=UserRole.ADMIN)
    target = make_user(name="To Delete")

    assert admin.can_delete(target) is True


def test_regular_user_cannot_delete(make_user) -> None:
    user = make_user(role=UserRole.USER)
    target = make_user()

    assert user.can_delete(target) is False
```

## 12. Polyfactory: factories for Pydantic

Prefer `polyfactory` for Pydantic, dataclass and SQLAlchemy models.

```python
from polyfactory.factories.pydantic_factory import ModelFactory

class UserFactory(ModelFactory[User]):
    """Generate all fields automatically User."""
    __model__ = User

    # Override selected fields
    role = UserRole.USER
    status = UserStatus.ACTIVE


def test_create_user():
    user = UserFactory.build()  # all fields contain valid values

    assert user.id is not None
    assert "@" in user.email


def test_admin_permissions():
    admin = UserFactory.build(role=UserRole.ADMIN)
    target = UserFactory.build()

    assert admin.can_delete(target)


def test_batch():
    users = UserFactory.batch(size=10)  # 10 users in one call
    assert len(users) == 10
```

## 13. Cleanup via yield

```python
# GOOD: yield-based cleanup
@pytest.fixture
def temp_dir() -> Iterator[Path]:
    """Temporary directory with automatic cleanup."""
    import tempfile, shutil
    path = Path(tempfile.mkdtemp())
    try:
        yield path
    finally:
        shutil.rmtree(path)


# GOOD: Async cleanup
@pytest.fixture
async def kafka_consumer(kafka_bootstrap: str) -> AsyncIterator[AIOKafkaConsumer]:
    """Kafka consumer with automatic cleanup."""
    consumer = AIOKafkaConsumer(
        "orders.events",
        bootstrap_servers=kafka_bootstrap,
        group_id="test-group",
    )
    await consumer.start()
    try:
        yield consumer
    finally:
        await consumer.stop()
```
