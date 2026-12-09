"""
Sprint 10 & 11: Security, EmailGuard, ErrorClassifier, and Log Redaction Tests.
"""
import pytest

from app.monitoring.logger import redact_sensitive_fields
from app.retry.error_classifier import ErrorCategory, classify_http_error
from app.security.email_guard import EmailGuard, EmailSuppressionError


def test_email_guard_blocks_outbound_mail_and_masks_non_prod():
    with pytest.raises(EmailSuppressionError):
        EmailGuard.validate_api_request("POST", "Accounts/123/actions/send_mail")
    with pytest.raises(EmailSuppressionError):
        EmailGuard.validate_api_request("POST", "invoices/123/email")

    # Plural /emails GET (read-only audit list) is permitted
    EmailGuard.validate_api_request("GET", "Accounts/123/Emails")

    assert EmailGuard.sanitize_email("alice@real.com", migration_env="development") == "alice@iahe.test"
    assert EmailGuard.sanitize_email("alice@real.com", migration_env="production") == "alice@real.com"


def test_logger_redacts_secrets_and_pii():
    event = {
        "event": "auth_attempt",
        "password": "my-secret-password",
        "consumer_secret": "12345",
        "authorization": "Bearer xyz123",
        "email": "mariann@example.com",
    }
    redacted = redact_sensitive_fields(None, "info", event)
    assert redacted["password"] == "***REDACTED***"
    assert redacted["consumer_secret"] == "***REDACTED***"
    assert redacted["authorization"] == "***REDACTED***"
    assert redacted["email"] == "ma***@example.com"


def test_error_classifier_distinguishes_transient_and_permanent():
    assert classify_http_error(429) == ErrorCategory.TRANSIENT
    assert classify_http_error(503) == ErrorCategory.TRANSIENT
    assert classify_http_error(401) == ErrorCategory.AUTH
    assert classify_http_error(400) == ErrorCategory.PERMANENT_VALIDATION
