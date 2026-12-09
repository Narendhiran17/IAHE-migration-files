"""
Sprint 9: Error Classification, Exponential Backoff + Jitter, and DLQ Routing.
Prevents retrying permanent validation errors (HTTP 400) indefinitely.
"""
from datetime import datetime, timedelta, timezone
from enum import Enum
import random


class ErrorCategory(str, Enum):
    TRANSIENT = "TRANSIENT"
    AUTH = "AUTH"
    PERMANENT_VALIDATION = "PERMANENT_VALIDATION"
    UNKNOWN = "UNKNOWN"


def classify_http_error(status_code: int | None) -> ErrorCategory:
    if status_code is None:
        return ErrorCategory.TRANSIENT
    if status_code in (429, 500, 502, 503, 504):
        return ErrorCategory.TRANSIENT
    if status_code in (401, 403):
        return ErrorCategory.AUTH
    if 400 <= status_code < 500:
        return ErrorCategory.PERMANENT_VALIDATION
    return ErrorCategory.UNKNOWN


def compute_next_retry_at(attempt: int, base_seconds: float = 5.0, max_seconds: float = 300.0) -> datetime:
    delay = min(max_seconds, base_seconds * (2 ** max(0, attempt - 1)))
    jitter = random.uniform(0.0, delay * 0.25)
    return datetime.now(timezone.utc) + timedelta(seconds=delay + jitter)
