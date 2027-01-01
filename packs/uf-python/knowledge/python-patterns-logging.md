---
type: Reference
title: "Logging"
topic: python-patterns-logging
version: 2
tags: [python, python312, logging]
---
# Part 5: Logging

## 19. structlog: structured logs

`print()` is reserved for CLI code. Structured logging is required.

```python
# BAD: print invisible in production, lacks levels and context
def process_payment(order_id: str, amount: float):
    print(f"Processing payment for {order_id}")
    print(f"Amount: {amount}")
    print("Done!")


# GOOD: structlog with bound context. Its default output is console text:
# configure JSONRenderer and merge_contextvars once at startup for production
# (see the contextvars section of python-patterns-concurrency).
import structlog

logger = structlog.get_logger()

def process_payment(order_id: str, amount: Decimal) -> PaymentResult:
    log = logger.bind(order_id=order_id, amount=str(amount))
    log.info("payment_processing_started")

    try:
        result = gateway.charge(amount)
        log.info("payment_completed", transaction_id=result.tx_id)
        return result
    except GatewayError as exc:
        log.exception("payment_failed", gateway=gateway.name)
        raise
```

**Event naming conventions:**
- snake_case in the past tense or present continuous: `payment_completed`, `user_created`, `request_started`
- Avoid sentences like `"Payment was completed"`. Use these for the message instead of the event

## 20. Stdlib logging: fallback

If structlog is unavailable, use stdlib `logging` with lazy formatting.

```python
import logging

logger = logging.getLogger(__name__)

# GOOD: lazy formatting saves CPU when DEBUG is disabled
logger.info("Processing payment: order=%s, amount=%s", order_id, amount)

# BAD: f-string runs even when the log entry is filtered out
logger.info(f"Processing payment: order={order_id}, amount={amount}")  # ❌
```
