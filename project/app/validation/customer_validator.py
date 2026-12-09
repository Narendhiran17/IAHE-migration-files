"""
Customer Record Validator (Module D / Data Quality).
Separates hard validation failures (quarantined to staging + audit.error_logs)
from non-blocking warnings (e.g., missing email).
"""
import re
from typing import Any

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_normalized_customer(record: dict[str, Any]) -> tuple[bool, str, list[dict[str, str]]]:
    """
    Validate a normalized customer dict.
    Returns (is_valid, validation_status, issues_list).
    validation_status is 'VALID', 'WARNING', or 'INVALID'.
    """
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    if not record.get("netsuite_id"):
        errors.append({"field": "netsuite_id", "code": "MISSING_PRIMARY_ID", "message": "netsuite_id is required"})

    if not record.get("display_name"):
        errors.append({"field": "display_name", "code": "MISSING_DISPLAY_NAME", "message": "display_name is required"})

    email = record.get("email")
    if email and not EMAIL_REGEX.match(email):
        warnings.append({"field": "email", "code": "INVALID_EMAIL_FORMAT", "message": f"Malformed email: {email}"})

    if errors:
        return False, "INVALID", errors + warnings
    if warnings:
        return True, "WARNING", warnings
    return True, "VALID", []
