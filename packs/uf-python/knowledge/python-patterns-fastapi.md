---
type: Reference
title: "FastAPI Patterns"
topic: python-patterns-fastapi
version: 1
tags: [python, python312, api, http]
---
# Part 8: FastAPI Patterns

## 27. APIRouter: modular structure

Group endpoints by router. Keep `main.py` for assembly.

```python
# BAD: Everything in main.py, 500 lines of endpoints
app = FastAPI()

@app.get("/users/{user_id}")
async def get_user(user_id: int): ...

@app.post("/users")
async def create_user(user: UserCreate): ...
# ... 50 more endpoints


# GOOD: Routers by domain
# src/myservice/api/users.py
from fastapi import APIRouter, Depends, status

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    """Look up a user by ID."""
    return await service.get_by_id(user_id)


# src/myservice/api/__init__.py
from fastapi import FastAPI
from myservice.api import users, orders, payments

def create_app() -> FastAPI:
    app = FastAPI(title="My Service", lifespan=lifespan)
    app.include_router(users.router)
    app.include_router(orders.router)
    app.include_router(payments.router)
    return app
```

## 28. Pydantic v2: validate at the boundary

```python
from pydantic import BaseModel, Field, field_validator, model_validator, computed_field
from typing import Self

class OrderItemCreate(BaseModel):
    """Order item."""
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0, le=10000)
    price: Decimal = Field(..., gt=0, decimal_places=2)


class OrderCreate(BaseModel):
    """Order creation data."""
    customer_id: int = Field(..., gt=0, description="ID of the customer")
    items: list[OrderItemCreate] = Field(..., min_length=1)
    discount_percent: float = Field(default=0, ge=0, le=100)
    comment: str | None = Field(default=None, max_length=500)

    @field_validator("items")
    @classmethod
    def validate_unique_products(cls, v: list[OrderItemCreate]) -> list[OrderItemCreate]:
        """Ensure unique products in an order."""
        product_ids = [item.product_id for item in v]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("Duplicate products in order")
        return v

    @model_validator(mode="after")
    def validate_total_limit(self) -> Self:
        """Enforce the order limit."""
        total = sum(item.price * item.quantity for item in self.items)
        if total > Decimal("1000000"):
            raise ValueError("Order exceeds the one million limit")
        return self

    @computed_field
    @property
    def total_items(self) -> int:
        """Total item count."""
        return len(self.items)
```

## 29. Depends(): DI in FastAPI

```python
from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

async def get_db() -> AsyncIterator[AsyncSession]:
    """Database session with automatic cleanup."""
    async with async_session_factory() as session:
        yield session

# Type alias for reuse
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_user_service(db: DbSession) -> UserService:
    """User service with injected session."""
    return UserService(repo=UserRepository(db))

UserServiceDep = Annotated[UserService, Depends(get_user_service)]


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, service: UserServiceDep) -> UserResponse:
    """Dependencies are injected automatically."""
    return await service.get_by_id(user_id)
```

## 30. Response Models, Status Codes, Validation

```python
from fastapi import status, Query, Path

class UserResponse(BaseModel):
    """User data response."""
    id: int
    email: str
    display_name: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)  # allows conversion from ORM

class UserListResponse(BaseModel):
    """Paginated list."""
    items: list[UserResponse]
    total: int
    page: int
    page_size: int


@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user",
)
async def create_user(body: UserCreate, service: UserServiceDep) -> UserResponse:
    """Create a user and return their data."""
    return await service.create(body)


@router.get("/", response_model=UserListResponse)
async def list_users(
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    *,
    service: UserServiceDep,
) -> UserListResponse:
    """Paginated user list."""
    return await service.list(page=page, page_size=page_size)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: Annotated[int, Path(gt=0, description="ID of the user")],
    service: UserServiceDep,
) -> UserResponse:
    """Look up a user by ID."""
    return await service.get_by_id(user_id)
```

## 31. Global Exception Handler

Consistent error response format.

```python
from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base application error with HTTP status."""
    def __init__(self, message: str, code: str, status_code: int = 400) -> None:
        self.message = message
        self.code = code
        self.status_code = status_code

class NotFoundError(AppError):
    def __init__(self, entity: str, entity_id: int | str) -> None:
        super().__init__(
            message=f"{entity} with id={entity_id} not found",
            code="NOT_FOUND",
            status_code=404,
        )

class ConflictError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, code="CONFLICT", status_code=409)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )


# The service raises meaningful exceptions
async def get_user(self, user_id: int) -> User:
    user = await self.repo.find_by_id(user_id)
    if user is None:
        raise NotFoundError("User", user_id)
    return user
```

## 32. Lifespan for startup/shutdown

`lifespan` context manager. `on_event` deprecated.

```python
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifecycle."""
    # Startup
    engine = create_async_engine(settings.database_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    app.state.db_engine = engine
    app.state.session_factory = session_factory
    logger.info("app_started", database=settings.database_url)

    yield  # application running

    # Shutdown
    await engine.dispose()
    logger.info("app_stopped")


app = FastAPI(title="My Service", lifespan=lifespan)
```

## 33. BackgroundTasks: lightweight background tasks

```python
from fastapi import BackgroundTasks

@router.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    body: OrderCreate,
    background_tasks: BackgroundTasks,
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderResponse:
    """Create an order. Send email in the background after responding."""
    order = await service.create(body)
    background_tasks.add_task(send_confirmation_email, order.id, order.customer_email)
    return order


async def send_confirmation_email(order_id: int, email: str) -> None:
    """Background delivery. Avoid rethrowing to protect the main flow."""
    try:
        await email_service.send(to=email, template="order_confirmation", order_id=order_id)
    except Exception:
        logger.exception("email_send_failed", order_id=order_id, email=email)
```

⚠️ Use Celery, RQ or Dramatiq for jobs lasting minutes or hours. Reserve BackgroundTasks for short operations.

## 34. Middleware: logic shared across endpoints

CORS, logging and authorization belong in middleware instead of individual handlers.

```python
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

# Standard CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log all HTTP requests with elapsed time."""

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000

        logger.info(
            "http_request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            elapsed_ms=round(elapsed_ms, 2),
        )
        return response


app.add_middleware(RequestLoggingMiddleware)
```

## 35. Settings via pydantic-settings

```python
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr

class Settings(BaseSettings):
    """Application configuration from environment variables and a .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Required
    database_url: str = Field(..., description="URL for the database connection")
    secret_key: SecretStr = Field(..., description="Secret key for JWT")

    # With defaults
    debug: bool = Field(default=False)
    app_name: str = Field(default="My Service")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    redis_url: str = Field(default="redis://localhost:6379/0")
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])


from functools import cache

@cache
def get_settings() -> Settings:
    """Settings singleton."""
    return Settings()


@router.get("/health")
async def health(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, object]:
    return {"app": settings.app_name, "debug": settings.debug}
```
