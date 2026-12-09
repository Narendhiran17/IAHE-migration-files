"""
Safeguards Package (R3, R5).
Provides strict read-only enforcement on NetSuite and multi-layered email suppression for Zoho CRM.
"""
from .read_only_guard import (
    ReadOnlyGuard,
    ReadOnlyViolationError,
    ReadOnlyCursor,
    ReadOnlyConnection,
)
from .email_guard import (
    EmailGuard,
    EmailSuppressionError,
)

__all__ = [
    "ReadOnlyGuard",
    "ReadOnlyViolationError",
    "ReadOnlyCursor",
    "ReadOnlyConnection",
    "EmailGuard",
    "EmailSuppressionError",
]
