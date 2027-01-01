---
type: Reference
title: "Async Concurrency & FastAPI Performance"
topic: python-patterns-concurrency
version: 2
tags: [python, python312, concurrency]
---
# Part 9: Async Concurrency & FastAPI Performance

Production FastAPI rules. Many failures arise from misusing the event loop, thread pool, connection pools and cancellation.

## 36. Event Loop Fundamentals

FastAPI/uvicorn = **one process = one event loop = one thread**. A blocking call in `async def` stalls **all** requests on that loop until it returns.

```
Thread 1 (Event Loop):
  ├─ request 1: await db.fetch()       ← await releases loop
  ├─ request 2: await http.get()       ← can run concurrently
  ├─ request 3: time.sleep(5)          ← ❌ BLOCKS all other requests for five seconds!
  └─ request 4: waiting... waiting... waiting...
```

**What blocks the loop:**
- `time.sleep()` instead of `asyncio.sleep()`
- `requests.get()` instead of `httpx.AsyncClient.get()`
- `psycopg2` (sync) instead of `asyncpg` or async SQLAlchemy
- `redis-py` sync API instead of `redis.asyncio`
- `boto3` (sync) instead of `aioboto3`
- `pymongo.MongoClient` (sync) instead of the PyMongo Async API (`AsyncMongoClient`)
- Reading and writing files with `open()` without `aiofiles` or `asyncio.to_thread`
- CPU-bound > 10ms (regex on long strings or gigabytes of JSON, ML inference)
- `subprocess.run()` instead of `asyncio.create_subprocess_exec`
- Expensive `json.dumps()` / `json.loads()` on large structures

**Detecting blocking calls:**
```python
# Event loop lag metric in production
async def measure_loop_lag() -> None:
    """Above 100 ms, check for blocking calls."""
    while True:
        start = time.perf_counter()
        await asyncio.sleep(0)
        lag_ms = (time.perf_counter() - start) * 1000
        if lag_ms > 100:
            logger.warning("event_loop_lag_high", lag_ms=lag_ms)
        await asyncio.sleep(1)


# uvloop: replacement for the built-in event loop, 2-4 times faster
# uvicorn --loop uvloop main:app
```

## 37. Sync vs Async Endpoints

FastAPI runs them **differently**:

| Endpoint | Execution context | When to use |
|---|---|---|
| `async def` | On event loop | Async I/O (asyncpg, httpx, redis.asyncio) |
| `def` (sync) | In the AnyIO thread pool (40 threads by default) | Sync libraries that would otherwise block the loop |

```python
# GOOD: async def with async libraries
@router.get("/users/{user_id}")
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)) -> UserResponse:
    user = await db.get(User, user_id)
    return UserResponse.model_validate(user)


# GOOD: sync def if a dependency is sync
@router.get("/legacy/users/{user_id}")
def get_user_legacy(user_id: int, db: Session = Depends(get_sync_db)) -> UserResponse:
    """psycopg2 sync: let FastAPI run it in the threadpool."""
    user = db.query(User).filter_by(id=user_id).one()
    return UserResponse.model_validate(user)


# CRITICAL BAD: sync library inside async def blocks the event loop!
@router.get("/users/{user_id}")
async def get_user_bad(user_id: int) -> UserResponse:
    user = sync_db.query(User).filter_by(id=user_id).one()  # ❌ BLOCKS the entire loop!
    return UserResponse.model_validate(user)
```

**Rule:** If an endpoint makes **even one blocking call**, declare it with `def` or wrap blocking operations in `asyncio.to_thread()`.

## 38. Threadpool Capacity

AnyIO threadpool defaults to **40 threads**. Each sync endpoint occupies one thread during execution. When all 40 are busy, sync requests queue up.

```python
from anyio import to_thread

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Increase the limit for many sync endpoints / DB sessions
    limiter = to_thread.current_default_thread_limiter()
    limiter.total_tokens = 100  # default 40
    yield
```

**Sizing guidelines:**
- Pure async service → keep the default (40 is ample).
- Mix sync/async → `max(40, average number of concurrent sync operations × 2)`.
- If a sync endpoint holds DB connection → `total_tokens >= db_pool.max_size`.

⚠️ Excessive limits increase thread stack memory (1 MB × N) and context switches.

## 39. Async Libraries: replacements

| Sync (avoid in async def) | Async alternative |
|---|---|
| `requests` | **`httpx.AsyncClient`** |
| `urllib.request` | **`httpx.AsyncClient`** or `aiohttp` |
| `psycopg2` / `psycopg` (sync) | **`asyncpg`** or `psycopg[async]` |
| SQLAlchemy 1.x sync | **SQLAlchemy 2.x async** + asyncpg |
| `redis-py` sync API | **`redis.asyncio`** (same package) |
| `pymongo.MongoClient` | **`pymongo.AsyncMongoClient`** (Motor is deprecated) |
| `boto3` | **`aioboto3`** or `aiobotocore` |
| `kafka-python` | **`aiokafka`** |
| `pika` (RabbitMQ) | **`aio-pika`** |
| `elasticsearch` (sync) | **`elasticsearch[async]`** |
| File I/O (`open()`) | **`aiofiles`** or `asyncio.to_thread(path.read_bytes)` |
| `subprocess.run` | **`asyncio.create_subprocess_exec`** |
| `time.sleep` | **`asyncio.sleep`** |
| `socket` | **`asyncio.open_connection`** |
| `imaplib` / `smtplib` | **`aioimaplib`** / `aiosmtplib` |

## 40. asyncio.to_thread: wrapping sync

When no async alternative exists, run the call in a thread pool.

```python
import asyncio

# GOOD: asyncio.to_thread (Python 3.9+): simple case
async def get_user_credit_score(user_id: int) -> int:
    """Sync credit_check_sdk has no async version."""
    return await asyncio.to_thread(credit_check_sdk.get_score, user_id)


# Type-safe wrapper
from typing import ParamSpec, TypeVar
from collections.abc import Callable

P = ParamSpec("P")
T = TypeVar("T")

async def run_blocking(func: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    """Run a blocking function in the threadpool."""
    return await asyncio.to_thread(func, *args, **kwargs)
```

**When `to_thread` cannot help:**
- CPU-bound in pure Python retains the GIL and can still block.
- Very fast calls (< 1 ms) may cost more to dispatch than they save.

## 41. CPU-bound: ProcessPoolExecutor

```python
from concurrent.futures import ProcessPoolExecutor

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.cpu_pool = ProcessPoolExecutor(max_workers=4)
    yield
    app.state.cpu_pool.shutdown(wait=True)


@router.post("/render-pdf")
async def render_pdf(data: RenderRequest, request: Request) -> bytes:
    """PDF rendering is CPU-bound, use a separate process."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        request.app.state.cpu_pool,
        render_pdf_sync,
        data.template_id,
        data.payload,
    )
```

⚠️ Arguments must be picklable. Consider Celery or a separate service for computations lasting more than a second.

## 42. Singleton Clients via Lifespan

Reuse clients across requests to avoid repeated HTTPS handshakes and preserve connection pooling.

```python
# BAD: new client per request
@router.get("/external-data")
async def get_data() -> dict:
    async with httpx.AsyncClient() as client:  # ❌
        response = await client.get("https://api.example.com/data")
        return response.json()


# GOOD: singleton via lifespan
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(connect=5.0, read=30.0, write=10.0, pool=5.0),
        limits=httpx.Limits(
            max_connections=100,
            max_keepalive_connections=20,
            keepalive_expiry=30.0,
        ),
    )
    app.state.db_pool = await asyncpg.create_pool(
        dsn=settings.database_url,
        min_size=10,
        max_size=50,
        max_inactive_connection_lifetime=300,
        command_timeout=30,
    )
    app.state.redis = redis.asyncio.from_url(
        settings.redis_url,
        max_connections=50,
        decode_responses=True,
    )

    yield

    # Graceful shutdown: reverse order
    await app.state.http_client.aclose()
    await app.state.redis.aclose()
    await app.state.db_pool.close()


def get_http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http_client

HttpClient = Annotated[httpx.AsyncClient, Depends(get_http_client)]


@router.get("/external-data")
async def get_data(client: HttpClient) -> dict:
    response = await client.get("https://api.example.com/data")
    return response.json()
```

**Separate clients for different services:**
```python
# Different timeouts and limits per backend
app.state.payment_client = httpx.AsyncClient(
    base_url="https://gateway.example.com",
    timeout=httpx.Timeout(60.0, connect=10.0),  # payment gateways are slow
    limits=httpx.Limits(max_connections=20),
)

app.state.notification_client = httpx.AsyncClient(
    base_url="https://notify.internal",
    timeout=httpx.Timeout(5.0),
    limits=httpx.Limits(max_connections=50),
)
```

## 43. Timeouts: for every operation

A network call without a timeout can hang indefinitely. Stalled requests can exhaust the connection pool, then the thread pool and eventually the service.

```python
# BAD: no timeout, could hang for hours
async with httpx.AsyncClient() as client:
    response = await client.get("https://slow-api.example.com")  # ❌


# GOOD: explicit timeout by phase
async with httpx.AsyncClient(
    timeout=httpx.Timeout(
        connect=5.0,    # establish TCP+TLS
        read=30.0,      # read after connect
        write=10.0,     # write (for POST)
        pool=5.0,       # wait for a free connection in the pool
    ),
) as client:
    response = await client.get("https://api.example.com")


# asyncio.timeout(): Python 3.11+, overall block timeout
async def fetch_with_budget(url: str, budget_seconds: float = 10.0) -> str:
    try:
        async with asyncio.timeout(budget_seconds):
            response = await client.get(url)
            return response.text
    except TimeoutError:
        logger.warning("fetch_timeout", url=url, budget=budget_seconds)
        raise


# Before 3.11: asyncio.wait_for
result = await asyncio.wait_for(slow_operation(), timeout=10.0)
```

**DB query timeouts**: are essential. One expensive query without a timeout can exhaust the entire pool.

```python
# asyncpg
pool = await asyncpg.create_pool(
    dsn=settings.database_url,
    command_timeout=30,
)

# SQLAlchemy 2.x
engine = create_async_engine(
    settings.database_url,
    connect_args={
        "command_timeout": 30,
        "server_settings": {"statement_timeout": "30000"},  # PG ms
    },
)
```

**Default budgets:**

| Operation | Connect | Read | Total |
|---|---|---|---|
| Internal LAN service | 1s | 5s | 10s |
| External API | 5s | 10s | 30s |
| Payment gateway | 10s | 30s | 60s |
| LLM API | 5s | 60s | 120s |
| DB query (OLTP) | 1s | 5s | 10s |
| DB query (report) | 1s | 30s | 60s |
| Redis | 0.5s | 1s | 2s |

Each endpoint should have a **total budget** below the sum of internal timeouts.

## 44. Connection Pools

Pool size **should not** follow CPU count. For async workloads, size the pool for expected concurrent operations.

```python
# Database (asyncpg)
pool = await asyncpg.create_pool(
    dsn=DATABASE_URL,
    min_size=10,
    max_size=50,
    max_inactive_connection_lifetime=300,
    max_queries=50000,
    command_timeout=30,
)


# SQLAlchemy 2.x async
engine = create_async_engine(
    DATABASE_URL,
    pool_size=20,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=3600,
    pool_pre_ping=True,
)


# Redis
redis_client = redis.asyncio.Redis(
    host=REDIS_HOST,
    max_connections=50,
    socket_timeout=2.0,
    socket_connect_timeout=2.0,
    health_check_interval=30,
    retry_on_timeout=True,
)


# httpx
client = httpx.AsyncClient(
    limits=httpx.Limits(
        max_connections=100,
        max_keepalive_connections=20,
        keepalive_expiry=30.0,
    ),
)
```

**Formula pool size:**
```
DB pool size = RPS × queries per request × query duration (s) × headroom   (Little's law)

Example: 200 RPS × 2 queries × 0.01 s = 4 connections busy on average → headroom 5x → pool_size = 20
```

**Metric:** `pool.in_use / pool.size`. Increase capacity if consistently above 80%. Reduce it below 10%.

## 45. asyncio.gather vs TaskGroup

```python
# gather: independent tasks and partial failures OK
async def get_dashboard(user_id: int) -> Dashboard:
    user, orders, balance = await asyncio.gather(
        fetch_user(user_id),
        fetch_orders(user_id),
        fetch_balance(user_id),
    )
    return Dashboard(user=user, orders=orders, balance=balance)


# Tolerate partial failures
async def aggregate_stats(user_ids: list[int]) -> list[UserStats | None]:
    """Keep other results if one user service fails."""
    results = await asyncio.gather(
        *(fetch_stats(uid) for uid in user_ids),
        return_exceptions=True,
    )
    return [r if not isinstance(r, Exception) else None for r in results]


# TaskGroup (3.11+): structured concurrency
# If any task fails, all others are cancel
async def get_dashboard(user_id: int) -> Dashboard:
    async with asyncio.TaskGroup() as tg:
        user_task = tg.create_task(fetch_user(user_id))
        orders_task = tg.create_task(fetch_orders(user_id))
        balance_task = tg.create_task(fetch_balance(user_id))

    return Dashboard(
        user=user_task.result(),
        orders=orders_task.result(),
        balance=balance_task.result(),
    )


# Handle group errors: except*
try:
    dashboard = await get_dashboard(user_id)
except* DBError as eg:
    for err in eg.exceptions:
        logger.exception("db_error", error=str(err))
    raise
except* HTTPError as eg:
    logger.warning("upstream_failures", count=len(eg.exceptions))
    raise
```

**Choosing an approach:**
- `gather`: independent tasks that tolerate partial failure.
- `TaskGroup`: related tasks that must succeed together.
- `as_completed`: process results in completion order.

⚠️ Without `return_exceptions=True`, gather propagates the first exception **while other tasks continue in the background** (resources may stay open).

## 46. Semaphore: limit concurrency

```python
# Limit concurrent calls to an external API
class RateLimitedClient:
    def __init__(self, client: httpx.AsyncClient, max_concurrent: int = 10) -> None:
        self._client = client
        self._semaphore = asyncio.Semaphore(max_concurrent)

    async def fetch(self, url: str) -> dict:
        async with self._semaphore:
            response = await self._client.get(url)
            return response.json()


# Process a batch with bounded concurrency
async def process_batch(items: list[Item], max_concurrent: int = 20) -> list[Result]:
    """Run at most 20 operations at once."""
    semaphore = asyncio.Semaphore(max_concurrent)

    async def process_one(item: Item) -> Result:
        async with semaphore:
            return await heavy_processing(item)

    return await asyncio.gather(*(process_one(item) for item in items))
```

## 47. Cancellation: CancelledError

When a client disconnects, FastAPI can cancel the task → `asyncio.CancelledError`.

```python
# CRITICAL BAD: swallows CancelledError and prevents cancellation.
# CancelledError is a BaseException (since 3.8): `except Exception` does not
# catch it, but a bare `except:`, `except BaseException` or an explicit
# `except asyncio.CancelledError` without `raise` does.
async def process_request():
    try:
        await long_operation()
    except BaseException:  # ❌ catches CancelledError and never re-raises
        logger.exception("error")
        return {"status": "error"}


# GOOD: if you catch CancelledError (to log it), re-raise it
async def process_request():
    try:
        await long_operation()
    except asyncio.CancelledError:
        logger.info("request_cancelled")
        raise  # REQUIRED for the task to stop
    except SomeBusinessError:
        logger.exception("business_error")
        return {"status": "error"}


# GOOD: cleanup on cancellation via try/finally
async def process_with_cleanup():
    resource = await acquire_resource()
    try:
        return await use_resource(resource)
    finally:
        await resource.release()  # runs even on CancelledError


# asyncio.shield(): protect a critical unit of work from cancellation.
# Shield the whole transaction (run as its own task), not a step inside it:
# the caller is still cancelled, the shielded task runs to commit.
async def _transfer(from_id: int, to_id: int, amount: Decimal) -> None:
    async with db_pool.acquire() as conn, conn.transaction():
        await conn.execute("UPDATE accounts SET balance = balance - $1 WHERE id = $2",
                           amount, from_id)
        await conn.execute("UPDATE accounts SET balance = balance + $1 WHERE id = $2",
                           amount, to_id)


async def transfer_money(from_id: int, to_id: int, amount: Decimal) -> None:
    task = asyncio.create_task(_transfer(from_id, to_id, amount))
    background_tasks.add(task)  # keep a strong reference (see section 48)
    task.add_done_callback(background_tasks.discard)
    await asyncio.shield(task)  # client disconnect cancels us, not the transfer
```

## 48. Fire-and-forget tasks safely

`asyncio.create_task()` without a strong reference the task may be collected by GC.

```python
# BAD: task may be lost
async def notify():
    asyncio.create_task(send_email())  # ❌ no reference → possible GC


# GOOD: TaskManager for fire-and-forget
class TaskManager:
    """Fire-and-forget task manager with guaranteed lifecycle."""

    def __init__(self) -> None:
        self._tasks: set[asyncio.Task] = set()

    def spawn(self, coro: Awaitable[None]) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    async def shutdown(self, timeout: float = 30.0) -> None:
        if not self._tasks:
            return
        try:
            async with asyncio.timeout(timeout):
                await asyncio.gather(*self._tasks, return_exceptions=True)
        except TimeoutError:
            for task in self._tasks:
                if not task.done():
                    task.cancel()


# Usage
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.tasks = TaskManager()
    yield
    await app.state.tasks.shutdown()


@router.post("/orders")
async def create_order(body: OrderCreate, request: Request) -> OrderResponse:
    order = await order_service.create(body)
    request.app.state.tasks.spawn(send_confirmation_email(order))
    return order
```

⚠️ **BackgroundTasks vs fire-and-forget vs Celery:**
- `BackgroundTasks`: after the response in the same process. **Process failure loses the task**.
- `create_task` + TaskManager: similar, independent of request.
- **Celery / Dramatiq / Arq / Taskiq**: for reliability (persistent queue, retries). Use for critical work (confirmation emails, billing).

## 49. Database in async code

```python
# session.py
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

engine = create_async_engine(
    settings.database_url,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600,
)

session_factory = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,  # critical for async
    autoflush=False,
)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
```

**Lazy loading is prohibited** due to `MissingGreenlet` or hidden blocking.

```python
# BAD: lazy loading in async
user = await session.get(User, user_id)
print(user.orders)  # ❌ implicit IO in async context


# GOOD: eager loading via selectinload (separate SELECT)
from sqlalchemy.orm import selectinload, joinedload

user = await session.scalar(
    select(User)
    .options(selectinload(User.orders))
    .where(User.id == user_id),
)


# joinedload: JOIN for one-to-one
user = await session.scalar(
    select(User)
    .options(joinedload(User.profile))
    .where(User.id == user_id),
)
```

**Strategies eager loading:**
- `selectinload`: separate `SELECT WHERE id IN (...)`. Good for one-to-many.
- `joinedload`: JOIN. For one-to-one and small one-to-many.

**Transactions:**
```python
async def transfer(session: AsyncSession, from_id: int, to_id: int, amount: Decimal) -> None:
    async with session.begin():
        from_account = await session.get(Account, from_id, with_for_update=True)
        to_account = await session.get(Account, to_id, with_for_update=True)

        if from_account.balance < amount:
            raise InsufficientFundsError()

        from_account.balance -= amount
        to_account.balance += amount
    # commit on exit, rollback on exception
```

**Bulk operations:**
```python
# 10K records
await session.execute(insert(OrderItem), [{...} for p in products])
await session.commit()


# Upsert (PostgreSQL)
from sqlalchemy.dialects.postgresql import insert as pg_insert

stmt = pg_insert(User).values(rows).on_conflict_do_update(
    index_elements=["email"],
    set_={"updated_at": func.now()},
)
await session.execute(stmt)
```

## 50. Race Conditions: async ≠ no race

Async: concurrent, runs on one thread. Tasks can switch at `await` points → race conditions.

```python
# BAD: classic check-then-act race
class CounterService:
    def __init__(self) -> None:
        self._count = 0

    async def increment_if_below(self, limit: int) -> None:
        if self._count < limit:        # ← a switch can occur here
            await asyncio.sleep(0)     # ← between check and act
            self._count += 1           # ← race! May exceed limit


# GOOD: asyncio.Lock for the critical section
class CounterService:
    def __init__(self) -> None:
        self._count = 0
        self._lock = asyncio.Lock()

    async def increment_if_below(self, limit: int) -> bool:
        async with self._lock:
            if self._count >= limit:
                return False
            await asyncio.sleep(0)
            self._count += 1
            return True
```

**Distributed locks** across pods using Redis:
```python
async def acquire_lock(redis: Redis, key: str, ttl: int = 30) -> str | None:
    """Return a token if the lock was acquired."""
    token = secrets.token_hex(16)
    acquired = await redis.set(key, token, nx=True, ex=ttl)
    return token if acquired else None


async def release_lock(redis: Redis, key: str, token: str) -> None:
    """Release only if the token matches (protect other owners)."""
    lua = """
    if redis.call('GET', KEYS[1]) == ARGV[1] then
        return redis.call('DEL', KEYS[1])
    else
        return 0
    end
    """
    await redis.eval(lua, 1, key, token)
```

**Pessimistic vs Optimistic vs Idempotency keys:**

| Pattern | When |
|---|---|
| Pessimistic (`SELECT FOR UPDATE`) | Frequent conflicts and short transactions |
| Optimistic (version column) | Rare conflicts, readers remain unblocked |
| Idempotency keys | External APIs, safe re-try |

```python
# Idempotency using a request key
@router.post("/payments")
async def create_payment(
    body: PaymentCreate,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    db: DbSession,
    redis: RedisDep,
) -> PaymentResponse:
    """Return the previous result for a processed key."""
    cache_key = f"idempotency:payment:{idempotency_key}"
    if cached := await redis.get(cache_key):
        return PaymentResponse.model_validate_json(cached)

    payment = await payment_service.create(db, body)
    response = PaymentResponse.model_validate(payment)
    await redis.set(cache_key, response.model_dump_json(), ex=86400)
    return response
```

## 51. Context Propagation: contextvars

`threading.local` does not isolate coroutines sharing one thread.

```python
# BAD: threading.local: all coroutines see the same value
import threading
_request_context = threading.local()


# GOOD: contextvars: propagates across await points, isolated per-task
from contextvars import ContextVar

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
user_id_var: ContextVar[int | None] = ContextVar("user_id", default=None)
tenant_id_var: ContextVar[str | None] = ContextVar("tenant_id", default=None)


# Pure ASGI middleware sets request_id for the entire request.
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Do not use BaseHTTPMiddleware here: Starlette documents that it stops
# ContextVar changes from propagating.
class RequestIdMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        request_id = headers.get(b"x-request-id", b"").decode() or str(uuid4())
        token = request_id_var.set(request_id)

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).append(
                    (b"x-request-id", request_id.encode())
                )
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            request_id_var.reset(token)


# structlog with contextvars included in each entry
import structlog

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,  # collects all ContextVar
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
    cache_logger_on_first_use=True,  # significant perf bonus
)


# Bind context in the same pure ASGI middleware, before calling the app
structlog.contextvars.clear_contextvars()
structlog.contextvars.bind_contextvars(
    request_id=request_id, path=scope["path"], method=scope["method"]
)
# all logs for this request automatically include request_id, path, method
```

## 52. Logging without blocking

`FileHandler.emit()` calls synchronous `write()`. Busy disks or network file systems can block the event loop.

```python
# BAD: file writes block the loop
logging.basicConfig(handlers=[logging.FileHandler("app.log")])


# GOOD: QueueHandler + QueueListener: asynchronous writes
from logging.handlers import QueueHandler, QueueListener
from queue import Queue

log_queue: Queue = Queue(maxsize=10000)
queue_handler = QueueHandler(log_queue)

file_handler = logging.FileHandler("app.log")
listener = QueueListener(log_queue, file_handler, respect_handler_level=True)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    listener.start()
    yield
    listener.stop()


root_logger = logging.getLogger()
root_logger.addHandler(queue_handler)
```

⚠️ In Docker or Kubernetes, **stdout** usually suffices. The orchestrator handles.

## 53. Streaming Responses

`return huge_dict` loads 1 GB into memory. For large datasets: `StreamingResponse`.

```python
# BAD: materialize a million records in memory
@router.get("/export/orders.csv")
async def export_csv(db: DbSession) -> Response:
    orders = await db.execute(select(Order))  # ❌ everything in memory
    csv_text = render_csv(orders.scalars().all())
    return Response(csv_text, media_type="text/csv")


# GOOD: streaming via async generator
from fastapi.responses import StreamingResponse

async def stream_orders_csv(db: AsyncSession) -> AsyncIterator[str]:
    """Stream CSV rows as the database returns them."""
    yield "id,customer_id,total,created_at\n"

    stmt = select(Order).execution_options(yield_per=1000)
    async for order in await db.stream_scalars(stmt):
        yield f"{order.id},{order.customer_id},{order.total},{order.created_at.isoformat()}\n"


@router.get("/export/orders.csv")
async def export_csv(db: DbSession) -> StreamingResponse:
    return StreamingResponse(
        stream_orders_csv(db),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=orders.csv"},
    )


# Upload large files in chunks
import aiofiles

@router.post("/upload")
async def upload(file: UploadFile) -> dict:
    """Stream the file to disk."""
    target = Path(f"/uploads/{file.filename}")
    async with aiofiles.open(target, "wb") as out:
        while chunk := await file.read(64 * 1024):  # 64KB
            await out.write(chunk)
    return {"filename": file.filename, "size": target.stat().st_size}
```

## 54. Workers & Deployment

On Kubernetes or any orchestrator that replicates containers, run **one
Uvicorn process per container** (`fastapi run` or `uvicorn` without
`--workers`) and scale with replicas: the orchestrator already restarts and
load-balances, and a process manager inside the container duplicates it.
Use `--workers` only on a single host without an orchestrator. Move CPU-bound
work to a process pool or a task queue rather than adding workers.

```bash
# Single host with Gunicorn supervision: the uvicorn-worker package
# (uvicorn.workers.UvicornWorker is deprecated)
gunicorn myservice.api:app \
    --worker-class uvicorn_worker.UvicornWorker \
    --workers 4 \
    --bind 0.0.0.0:8000 \
    --timeout 60 \
    --graceful-timeout 30 \
    --keep-alive 5 \
    --max-requests 10000 \
    --max-requests-jitter 1000


# Container: one process, replicas do the scaling
uvicorn myservice.api:app \
    --host 0.0.0.0 \
    --port 8000 \
    --loop uvloop \
    --http httptools \
    --limit-concurrency 1000 \
    --timeout-keep-alive 5
```

`--max-requests` is optional leak mitigation: it recycles a worker after N requests. Fix the leak when you can.

**Graceful shutdown**: on `SIGTERM`:
1. Stop accepting new connections.
2. Wait for in-flight requests (with a deadline).
3. Close pools in reverse order.

```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Startup
    app.state.http_client = httpx.AsyncClient(...)
    app.state.db_pool = await asyncpg.create_pool(...)
    app.state.tasks = TaskManager()
    logger.info("app_started")

    yield

    # Shutdown: reverse order
    logger.info("app_shutting_down")
    await app.state.tasks.shutdown(timeout=30)        # 1. wait for background
    await app.state.http_client.aclose()              # 2. close HTTP
    await app.state.db_pool.close()                   # 3. close the database
    logger.info("app_stopped")
```

⚠️ In Kubernetes, set `terminationGracePeriodSeconds` to > graceful timeout.

**Health checks safely:**
```python
@router.get("/health/liveness", include_in_schema=False)
async def liveness() -> dict[str, str]:
    """Check process health without checking dependencies.
    On failure, Kubernetes restarts the pod."""
    return {"status": "ok"}


@router.get("/health/readiness", include_in_schema=False)
async def readiness(db: DbSession, redis: RedisDep) -> dict[str, object]:
    """Check dependencies before accepting traffic.
    On failure, Kubernetes removes the pod from service endpoints."""
    checks: dict[str, str] = {}
    overall_ok = True

    try:
        async with asyncio.timeout(2.0):
            await db.execute(text("SELECT 1"))
            checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc}"
        overall_ok = False

    try:
        async with asyncio.timeout(1.0):
            await redis.ping()
            checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"
        overall_ok = False

    if not overall_ok:
        raise HTTPException(status_code=503, detail=checks)
    return {"status": "ok", "checks": checks}
```

⚠️ **Keep liveness checks lightweight** to prevent cascading restarts when a dependency flaps.

## 55. Backpressure & Resilience

```bash
# Concurrency limit per server
uvicorn myservice.api:app --limit-concurrency 1000
# Above 1,000 concurrent connections, reject requests with 503
# Fail fast to avoid prolonged overload
```

**Rate limiting**: limits shared across replicas need a shared store (Redis),
or the ingress or API gateway in front of the service. Look up the limiter
library's API at the locked version: these libraries change their setup API
between minor releases.

**Circuit breaker** for an unreliable upstream: use a breaker that is native
to asyncio, such as `purgatory`. A sync breaker (`pybreaker`) used as a
decorator on an `async def` records success as soon as the coroutine object
is created, before the `await`, so it never opens.
```python
from purgatory import AsyncCircuitBreakerFactory

breakers = AsyncCircuitBreakerFactory(default_threshold=5, default_ttl=30)


@breakers("payment-gateway")
async def call_payment_gateway(amount: Decimal) -> PaymentResult:
    """After five consecutive failures, fail fast for 30 seconds."""
    return await payment_client.charge(amount)
```

**Retries with exponential backoff:**
```python
# pip install tenacity
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type(httpx.HTTPError),
    reraise=True,
)
async def fetch_with_retry(url: str) -> dict:
    response = await client.get(url)
    response.raise_for_status()
    return response.json()
```

## 56. Anti-patterns Cheatsheet

```python
# ─── Sync client in async ────────────────────────────────────────
# ❌ NEVER:
async def handler():
    response = requests.get(url)            # blocking event loop

# ✅ ALWAYS:
async def handler(client: HttpClient):
    response = await client.get(url)


# ─── Creating a client in handler ─────────────────────────────────
# ❌ NEVER:
async def handler():
    async with httpx.AsyncClient() as c:    # new pool every time
        ...

# ✅ ALWAYS: singleton via lifespan


# ─── Requests without timeouts ───────────────────────────────────────
# ❌ NEVER:
async with httpx.AsyncClient() as c:
    await c.get(url)

# ✅ ALWAYS:
async with httpx.AsyncClient(timeout=httpx.Timeout(30, connect=5)) as c:
    await c.get(url)


# ─── time.sleep ─────────────────────────────────────────────────
# ❌ NEVER:
async def retry():
    time.sleep(1)                           # blocking event loop

# ✅ ALWAYS:
async def retry():
    await asyncio.sleep(1)


# ─── Swallowing CancelledError ──────────────────────────────────
# ❌ DANGEROUS (bare except and BaseException catch cancellation):
try:
    await long()
except BaseException:
    pass

# ✅ ALWAYS: catch Exception (CancelledError is not one), or re-raise
try:
    await long()
except Exception:
    handle()


# ─── functools cache on I/O results ─────────────────────────────
# ❌ NEVER: per-process, never invalidated, caches the coroutine object
@lru_cache
async def get_settings_for(user_id): ...

# ✅ ALWAYS: functools caches for pure functions only; a TTL cache with
# invalidation, or the data store, for database and remote data


# ─── Lazy loading in async SQLAlchemy ────────────────────────────
# ❌ NEVER:
user = await session.get(User, uid)
print(user.orders)                          # MissingGreenlet

# ✅ ALWAYS:
user = await session.scalar(
    select(User).options(selectinload(User.orders)).where(User.id == uid)
)


# ─── threading.local in async ────────────────────────────────────
# ❌ NEVER:
_ctx = threading.local()
_ctx.user = current_user

# ✅ ALWAYS:
user_var: ContextVar[User] = ContextVar("user")
user_var.set(current_user)


# ─── fire-and-forget without keeping a reference ───────────────────────
# ❌ NEVER:
asyncio.create_task(send_email())           # GC may kill

# ✅ ALWAYS: TaskManager with _tasks: set[Task]


# ─── Global mutable state without Lock ──────────────────────────
# ❌ NEVER:
_counter = 0
async def inc():
    global _counter
    _counter += 1                           # race between await

# ✅ ALWAYS: asyncio.Lock or Redis INCR


# ─── Unbounded gather ───────────────────────────────────────────
# ❌ NEVER:
await asyncio.gather(*(fetch(u) for u in 100_000_users))  # 100K sockets

# ✅ ALWAYS: Semaphore or batch


# ─── sync session in async endpoint ──────────────────────────────
# ❌ NEVER:
@router.get("/users")
async def get_users(db: Session = Depends(get_sync_db)):
    users = db.query(User).all()            # sync IO in async!

# ✅ ALWAYS:
async def get_users(db: AsyncSession = Depends(get_async_db)):
    result = await db.execute(select(User))
    return result.scalars().all()


# ─── BackgroundTasks for critical operations ─────────────────────
# ❌ NEVER:
@router.post("/payment")
async def pay(bg: BackgroundTasks):
    bg.add_task(charge_card, ...)           # lost if the pod fails

# ✅ ALWAYS: Celery/Dramatiq/Arq with persistent queue
```
