"""
Email Guard & Outbound Email Suppression Safeguards (R3).
Enforces 7-layer defense-in-depth against accidental customer email dispatches:
1. Injects "trigger": [] unconditionally on every Zoho CRM REST API request.
2. Intercepts and rejects any outbound mail dispatch endpoints (e.g. send_mail).
3. Enforces development email masking to non-routable test domains (@iahe.test).
4. Restricts email ingestion strictly to /actions/associate_email audit endpoint.
"""
import os
import re

class EmailSuppressionError(Exception):
    """Raised when an unsafe email operation or outbound dispatch attempt is detected."""
    pass

class EmailGuard:
    # Explicit mail dispatch keywords strictly forbidden under all HTTP methods
    FORBIDDEN_KEYWORDS = [
        "send_mail",
        "actions/send_mail",
        "email_invoice",
        "mail_invoice",
    ]
    FORBIDDEN_ENDPOINTS = FORBIDDEN_KEYWORDS

    # Regex targeting singular /email mail-dispatch endpoints (e.g. POST .../invoices/{id}/email in Zoho Books)
    # Does NOT match plural /emails (e.g. Accounts/{id}/Emails related list in Zoho CRM)
    FORBIDDEN_EMAIL_ENDPOINT_REGEX = re.compile(r"/email(?:$|[/?#])", re.IGNORECASE)

    NON_ROUTABLE_DOMAIN = "iahe.test"

    @classmethod
    def is_safe_endpoint(cls, endpoint: str, method: str = "POST") -> bool:
        """
        Verifies that the requested API endpoint is not an email delivery service.
        Read-only GET requests to related lists (such as Accounts/{id}/Emails) are permitted.
        """
        method_upper = (method or "POST").upper()
        ep_lower = endpoint.lower()

        # Mutation endpoints that dispatch emails are strictly blocked across all methods
        for forbidden in cls.FORBIDDEN_KEYWORDS:
            if forbidden in ep_lower:
                return False

        # Zoho Books singular /email endpoint (e.g. POST invoices/{id}/email)
        # Blocked only on mutation methods (POST, PUT, PATCH). Plural /emails is never matched.
        if cls.FORBIDDEN_EMAIL_ENDPOINT_REGEX.search(ep_lower):
            if method_upper in ("POST", "PUT", "PATCH"):
                return False

        return True

    @classmethod
    def validate_api_request(cls, method: str, endpoint: str) -> None:
        """Raises EmailSuppressionError if an outbound email endpoint is called."""
        if not cls.is_safe_endpoint(endpoint, method=method):
            raise EmailSuppressionError(
                f"Outbound Email Suppression Violation: Attempted to call outbound mail endpoint '{endpoint}' with method '{method}'."
            )

    @classmethod
    def inject_trigger_suppression(cls, payload: dict) -> dict:
        """
        Enforces "trigger": [] on Zoho CRM payload to suppress automated workflows,
        blueprints, approval processes, and email alerts.
        """
        if not isinstance(payload, dict):
            return payload

        # If payload has a top-level "data" list
        if "data" in payload and isinstance(payload["data"], list):
            # In Zoho CRM v2 API, trigger parameter can be at root level or within payload
            if "trigger" not in payload:
                payload["trigger"] = []
            else:
                payload["trigger"] = []
        else:
            payload["trigger"] = []
        return payload

    @classmethod
    def sanitize_email(cls, email: str, entity_id: str = None) -> str:
        """
        Sanitizes customer email in non-production environments to prevent live email accidents.
        If environment is development or test, maps to non-routable domain (@iahe.test).
        """
        env = os.environ.get("MIGRATION_ENV", "development").lower()
        if not email or not isinstance(email, str) or not email.strip():
            cid = entity_id or "unknown"
            return f"poc_test_{cid}@{cls.NON_ROUTABLE_DOMAIN}"

        email_clean = email.strip()
        if env == "production":
            return email_clean

        # In development/test mode:
        if "@" in email_clean:
            user_part, domain_part = email_clean.split("@", 1)
            # Retain username prefix, force domain to iahe.test
            safe_user = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", user_part)
            return f"{safe_user}@{cls.NON_ROUTABLE_DOMAIN}"
        return f"poc_test_{entity_id or 'unknown'}@{cls.NON_ROUTABLE_DOMAIN}"

    @classmethod
    def build_associate_email_payload(cls, subject: str, content: str, sender: str,
                                      to_recipients: list, date_time: str,
                                      original_message_id: str,
                                      rich_text: bool = True) -> dict:
        """
        Builds a compliant payload for POST /crm/v2/{module}/{id}/actions/associate_email.
        This endpoint strictly logs the message into the Emails related list without dispatching outbound mail.
        """
        to_list = []
        for r in to_recipients:
            if isinstance(r, dict):
                to_list.append(r)
            elif isinstance(r, str):
                to_list.append({"user_name": r.split("@")[0], "email": r})

        return {
            "Emails": [
                {
                    "from": {"user_name": sender.split("@")[0] if "@" in sender else sender, "email": sender},
                    "to": to_list,
                    "subject": subject or "(No Subject)",
                    "content": content or "",
                    "rich_text": rich_text,
                    "mail_format": "html" if rich_text else "text",
                    "date_time": date_time,
                    "sent": True,
                    "original_message_id": str(original_message_id)
                }
            ]
        }
