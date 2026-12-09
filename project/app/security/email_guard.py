"""
Sprint 8: Outbound Email Suppression Safeguard (R3).
Carried over and hardened from legacy MIGRATION_PACKAGE/safeguards/email_guard.py:
1. Unconditionally injects "trigger": [] on Zoho CRM mutation payloads.
2. Blocks outbound email dispatch endpoints (send_mail, email_invoice, singular /email).
3. Masks customer emails to @iahe.test when MIGRATION_ENV != 'production'.
"""
import re
from typing import Any


class EmailSuppressionError(Exception):
    """Raised when an unsafe outbound email operation is attempted."""
    pass


class EmailGuard:
    FORBIDDEN_KEYWORDS = ("send_mail", "actions/send_mail", "email_invoice", "mail_invoice")
    FORBIDDEN_EMAIL_ENDPOINT_REGEX = re.compile(r"/email(?:$|[/?#])", re.IGNORECASE)
    NON_ROUTABLE_DOMAIN = "iahe.test"

    @classmethod
    def validate_api_request(cls, method: str, endpoint: str) -> None:
        method_upper = (method or "POST").upper()
        ep_lower = endpoint.lower()
        for kw in cls.FORBIDDEN_KEYWORDS:
            if kw in ep_lower:
                raise EmailSuppressionError(f"Forbidden outbound email endpoint: {endpoint}")
        if method_upper in ("POST", "PUT", "PATCH") and cls.FORBIDDEN_EMAIL_ENDPOINT_REGEX.search(ep_lower):
            raise EmailSuppressionError(f"Forbidden singular /email mutation endpoint: {endpoint}")

    @classmethod
    def inject_trigger_suppression(cls, payload: dict[str, Any]) -> dict[str, Any]:
        if isinstance(payload, dict):
            payload["trigger"] = []
        return payload

    @classmethod
    def sanitize_email(cls, email: str | None, entity_id: str | None = None, migration_env: str = "development") -> str:
        if not email or not email.strip():
            return f"poc_test_{entity_id or 'unknown'}@{cls.NON_ROUTABLE_DOMAIN}"
        cleaned = email.strip()
        if migration_env.lower() == "production":
            return cleaned
        if "@" in cleaned:
            user_part = re.sub(r"[^a-zA-Z0-9_.\-]", "_", cleaned.split("@", 1)[0])
            return f"{user_part}@{cls.NON_ROUTABLE_DOMAIN}"
        return f"poc_test_{entity_id or 'unknown'}@{cls.NON_ROUTABLE_DOMAIN}"
