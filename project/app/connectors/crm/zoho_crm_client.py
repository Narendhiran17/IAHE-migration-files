"""
Sprint 8: Zoho CRM REST API v2 Client (Module G).
- OAuth 2.0 refresh_token lifecycle
- Batched Upsert (max 100 records/call) with duplicate_check_fields
- Enforces EmailGuard (trigger suppression & outbound email blocking)
- Tracks X-API-CREDITS-REMAINING telemetry
"""
from typing import Any

import httpx

from app.config.settings import Settings, get_settings
from app.security.email_guard import EmailGuard


class ZohoCRMClient:
    MAX_BATCH_SIZE = 100

    def __init__(
        self,
        settings: Settings | None = None,
        http_client: httpx.Client | None = None,
        access_token: str | None = None,
    ):
        self.settings = settings or get_settings()
        self._client = http_client or httpx.Client(timeout=30.0)
        self.access_token = access_token
        self.last_credits_remaining: int | None = None

    def refresh_access_token(self) -> str:
        url = f"{self.settings.zoho_accounts_url.rstrip('/')}/oauth/v2/token"
        params = {
            "refresh_token": self.settings.zoho_refresh_token,
            "client_id": self.settings.zoho_client_id,
            "client_secret": self.settings.zoho_client_secret,
            "grant_type": "refresh_token",
        }
        res = self._client.post(url, params=params)
        res.raise_for_status()
        token = res.json().get("access_token")
        if not token:
            raise RuntimeError("Zoho OAuth response missing access_token")
        self.access_token = token
        return token

    def request(
        self,
        method: str,
        endpoint: str,
        json_payload: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        method_upper = method.upper()
        EmailGuard.validate_api_request(method_upper, endpoint)
        if json_payload is not None and method_upper in ("POST", "PUT", "PATCH"):
            EmailGuard.inject_trigger_suppression(json_payload)

        if not self.access_token:
            self.refresh_access_token()

        url = f"{self.settings.zoho_api_domain.rstrip('/')}/crm/v2/{endpoint.lstrip('/')}"
        for attempt in range(2):
            headers = {
                "Authorization": f"Zoho-oauthtoken {self.access_token}",
                "Content-Type": "application/json",
            }
            res = self._client.request(method_upper, url, json=json_payload, params=params, headers=headers)
            if "X-API-CREDITS-REMAINING" in res.headers:
                try:
                    self.last_credits_remaining = int(res.headers["X-API-CREDITS-REMAINING"])
                except ValueError:
                    pass
            if res.status_code == 401 and attempt == 0:
                self.refresh_access_token()
                continue
            return res
        return res

    def upsert_records(
        self,
        module: str,
        records: list[dict[str, Any]],
        duplicate_check_fields: list[str] | None = None,
    ) -> httpx.Response:
        """Upsert up to 100 records into a Zoho CRM module."""
        if not records:
            raise ValueError("records must not be empty")
        if len(records) > self.MAX_BATCH_SIZE:
            raise ValueError(f"Zoho CRM Upsert max batch size is {self.MAX_BATCH_SIZE}, got {len(records)}")

        ext_field = self.settings.zoho_crm_external_id_field
        payload: dict[str, Any] = {
            "data": records,
            "duplicate_check_fields": duplicate_check_fields or [ext_field],
            "trigger": [],
        }
        return self.request("POST", f"{module}/upsert", json_payload=payload)
