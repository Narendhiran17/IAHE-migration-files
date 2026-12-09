"""
Sprint 10: Structured JSON Logger with Automatic Sensitive-Data Masking.
Masks secrets, tokens, passwords, and PII before emitting structured logs.
"""
import logging
import re
from typing import Any

import structlog

SENSITIVE_KEYS = {
    "password",
    "passwd",
    "secret",
    "token",
    "access_token",
    "refresh_token",
    "consumer_key",
    "consumer_secret",
    "token_id",
    "token_secret",
    "authorization",
    "api_key",
}


def mask_email(value: str) -> str:
    if "@" not in value:
        return "***"
    user, domain = value.split("@", 1)
    prefix = user[:2] if len(user) > 2 else user[:1]
    return f"{prefix}***@{domain}"


def redact_sensitive_fields(_logger: Any, _method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    for k, v in list(event_dict.items()):
        kl = k.lower()
        if any(sk in kl for sk in SENSITIVE_KEYS):
            event_dict[k] = "***REDACTED***"
        elif kl == "email" and isinstance(v, str):
            event_dict[k] = mask_email(v)
        elif isinstance(v, str) and re.search(r"Bearer\s+\S+|Zoho-oauthtoken\s+\S+", v, re.IGNORECASE):
            event_dict[k] = "***REDACTED_TOKEN***"
    return event_dict


def configure_logging(log_level: str = "INFO") -> None:
    logging.basicConfig(level=getattr(logging, log_level.upper(), logging.INFO))
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.add_log_level,
            redact_sensitive_fields,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level.upper(), logging.INFO)
        ),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "platform"):
    return structlog.get_logger(name)
