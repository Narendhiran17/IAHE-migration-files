"""
Zoho CRM REST API Connector with Automatic OAuth2 Token Lifecycle,
Email Suppression Safeguards, Rate-Limit Backoff, and Telemetry Instrumentation.
"""
import json
import os
import time
from typing import Dict, List, Any, Optional, Tuple

import requests

from config.settings import (
    ZOHO_CLIENT_ID,
    ZOHO_CLIENT_SECRET,
    ZOHO_REFRESH_TOKEN,
    ZOHO_API_DOMAIN,
    ZOHO_TOKENS_CACHE_FILE,
)
from safeguards.email_guard import EmailGuard, EmailSuppressionError
from benchmarking.telemetry import get_telemetry


class ZohoCRMClient:
    """
    Enterprise-grade Zoho CRM API v2 Client.
    Guarantees trigger suppression and logs credit telemetry.
    """
    def __init__(self):
        self.client_id = ZOHO_CLIENT_ID
        self.client_secret = ZOHO_CLIENT_SECRET
        self.refresh_token = ZOHO_REFRESH_TOKEN
        self.api_domain = ZOHO_API_DOMAIN.rstrip("/")
        self.cache_file = ZOHO_TOKENS_CACHE_FILE
        self.access_token = self._load_cached_token()
        self.telemetry = get_telemetry()
        self._class_codes_cache: Optional[Dict[str, str]] = None

    def _load_cached_token(self) -> Optional[str]:
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("access_token")
            except Exception:
                pass
        return None

    def _save_cached_token(self, token: str):
        self.access_token = token
        os.makedirs(os.path.dirname(os.path.abspath(self.cache_file)), exist_ok=True)
        with open(self.cache_file, "w", encoding="utf-8") as f:
            json.dump({
                "access_token": token,
                "cached_at": time.time()
            }, f, indent=2)

    def refresh_access_token(self) -> str:
        """
        Refreshes Zoho OAuth2 access token via accounts.zoho.com.
        """
        url = "https://accounts.zoho.com/oauth/v2/token"
        params = {
            "refresh_token": self.refresh_token,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "refresh_token"
        }
        res = requests.post(url, params=params, timeout=20)
        if res.status_code == 200:
            data = res.json()
            new_token = data.get("access_token")
            if new_token:
                self._save_cached_token(new_token)
                return new_token
        raise RuntimeError(f"Failed to refresh Zoho CRM OAuth token: HTTP {res.status_code} - {res.text}")

    def request(self, method: str, endpoint: str, json_payload: Any = None,
                params: Dict[str, Any] = None, suppress_trigger: bool = True) -> requests.Response:
        """
        Dispatches HTTP request to Zoho CRM REST API v2 with automatic token refresh,
        rate-limit handling, trigger suppression, and credit consumption tracking.
        """
        method = method.upper()
        # Enforce outbound email safety
        EmailGuard.validate_api_request(method, endpoint)

        # Enforce fail-closed trigger suppression on all mutation endpoints (R3)
        if method in ("POST", "PUT", "PATCH"):
            if suppress_trigger is False:
                raise EmailSuppressionError(
                    f"Outbound Email Suppression Violation: suppress_trigger=False is strictly forbidden on {method} requests."
                )
            if json_payload and isinstance(json_payload, dict):
                EmailGuard.inject_trigger_suppression(json_payload)
        elif suppress_trigger and json_payload and isinstance(json_payload, dict):
            EmailGuard.inject_trigger_suppression(json_payload)

        if not self.access_token:
            self.refresh_access_token()

        url = f"{self.api_domain}/crm/v2/{endpoint.lstrip('/')}"
        max_retries = 3

        for attempt in range(max_retries):
            headers = {
                "Authorization": f"Zoho-oauthtoken {self.access_token}",
                "Content-Type": "application/json"
            }

            start = time.perf_counter()
            res = requests.request(method, url, json=json_payload, params=params, headers=headers, timeout=30)
            elapsed = time.perf_counter() - start

            # Parse credits remaining header if available
            credits_rem = None
            if "X-API-CREDITS-REMAINING" in res.headers:
                try:
                    credits_rem = int(res.headers["X-API-CREDITS-REMAINING"])
                except Exception:
                    pass

            self.telemetry.record_zoho_crm_call(
                method=method,
                endpoint=endpoint,
                duration_sec=elapsed,
                status_code=res.status_code,
                credits_remaining=credits_rem,
                credits_cost=1
            )

            # Handle 401 Unauthorized -> Refresh token and retry
            if res.status_code == 401:
                self.refresh_access_token()
                continue

            # Handle 429 Too Many Requests -> Backoff and retry
            if res.status_code == 429:
                wait_time = (2 ** attempt) * 2
                time.sleep(wait_time)
                continue

            return res

        return res

    def get_class_codes(self) -> Dict[str, str]:
        """
        Retrieves and caches Zoho CRM Class_Codes module records (Code string -> Record ID).
        """
        if self._class_codes_cache is not None:
            return self._class_codes_cache

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cache_path = os.path.join(base_dir, "all_crm_class_codes.json")

        if os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    self._class_codes_cache = json.load(f)
                    return self._class_codes_cache
            except Exception:
                pass

        class_map: Dict[str, str] = {}
        page = 1
        more_pages = True
        while more_pages:
            res = self.request("GET", f"Class_Codes?page={page}&per_page=200")
            if res.status_code == 200:
                data = res.json()
                for rec in data.get("data", []):
                    code = rec.get("Name") or rec.get("Class_Code")
                    if code:
                        class_map[code.strip()] = str(rec["id"])
                info = data.get("info", {})
                more_pages = info.get("more_records", False)
                page += 1
            else:
                break

        self._class_codes_cache = class_map
        return class_map

    def search_account(self, email: str = None, internal_id: str = None, entity_id: str = None) -> Optional[Dict[str, Any]]:
        """
        Locates an Account in Zoho CRM by Entity ID, Internal ID, or Email.
        """
        if entity_id:
            res = self.request("GET", f"Accounts/search?word={entity_id}")
            if res.status_code == 200:
                for r in res.json().get("data", []):
                    if str(r.get("Net_Suite_ID")) == str(entity_id) or str(entity_id) in (r.get("Account_Name") or ""):
                        return r

        if internal_id:
            res = self.request("GET", f"Accounts/search?criteria=(Internal_ID:equals:{internal_id})")
            if res.status_code == 200 and res.json().get("data"):
                return res.json()["data"][0]

        if email:
            res = self.request("GET", f"Accounts/search?email={email}")
            if res.status_code == 200 and res.json().get("data"):
                return res.json()["data"][0]

        return None

    def upsert_account(self, payload: Dict[str, Any], email: str = None,
                       internal_id: str = None, entity_id: str = None) -> Tuple[str, bool]:
        """
        Updates an existing Account or inserts a new one with strict trigger suppression.
        Returns (zoho_account_id, is_updated).
        """
        existing = self.search_account(email=email, internal_id=internal_id, entity_id=entity_id)
        if existing:
            zid = str(existing["id"])
            update_payload = {"data": [payload], "trigger": []}
            res = self.request("PUT", f"Accounts/{zid}", json_payload=update_payload)
            if res.status_code in [200, 201]:
                return zid, True
            raise RuntimeError(f"Failed to update Zoho Account {zid}: {res.text}")

        # Insert new Account
        create_payload = {"data": [payload], "trigger": []}
        res = self.request("POST", "Accounts", json_payload=create_payload)
        if res.status_code in [200, 201]:
            data = res.json()
            new_id = str(data["data"][0]["details"]["id"])
            return new_id, False
        raise RuntimeError(f"Failed to create Zoho Account: {res.text}")

    def upsert_contact(self, payload: Dict[str, Any], email: str = None) -> Tuple[str, bool]:
        """
        Upserts a Contact mapped to an Account.
        Returns (contact_id, is_updated).
        """
        existing_id = None
        if email:
            res = self.request("GET", f"Contacts/search?email={email}")
            if res.status_code == 200 and res.json().get("data"):
                existing_id = str(res.json()["data"][0]["id"])

        if existing_id:
            res = self.request("PUT", f"Contacts/{existing_id}", json_payload={"data": [payload], "trigger": []})
            if res.status_code in [200, 201]:
                return existing_id, True
        else:
            res = self.request("POST", "Contacts", json_payload={"data": [payload], "trigger": []})
            if res.status_code in [200, 201]:
                new_id = str(res.json()["data"][0]["details"]["id"])
                return new_id, False
        raise RuntimeError(f"Failed to upsert Contact: {res.text if res else 'Unknown error'}")

    def get_account_related_records(self, account_id: str, related_list_name: str) -> List[Dict[str, Any]]:
        """
        Retrieves child records under an Account related list with full pagination.
        """
        all_records = []
        page = 1
        while True:
            res = self.request("GET", f"Accounts/{account_id}/{related_list_name}", params={"per_page": 200, "page": page})
            if res.status_code == 200:
                body = res.json()
                data = body.get("data", [])
                all_records.extend(data)
                info = body.get("info", {})
                if not info.get("more_records"):
                    break
                page += 1
            elif res.status_code == 204:
                break
            else:
                break
        return all_records

    def create_record(self, module_name: str, payload: Dict[str, Any]) -> str:
        """
        Creates a single record in any Zoho CRM module with trigger suppression.
        """
        body = {"data": [payload], "trigger": []}
        res = self.request("POST", module_name, json_payload=body)
        if res.status_code in [200, 201]:
            data = res.json()
            if "data" in data and data["data"]:
                details = data["data"][0].get("details", {})
                return str(details.get("id"))
        raise RuntimeError(f"Failed to create record in {module_name}: {res.text}")

    def update_record(self, module_name: str, record_id: str, payload: Dict[str, Any]) -> str:
        """
        Updates an existing record in any Zoho CRM module with trigger suppression.
        """
        body = {"data": [payload], "trigger": []}
        res = self.request("PUT", f"{module_name}/{record_id}", json_payload=body)
        if res.status_code in [200, 201]:
            return record_id
        raise RuntimeError(f"Failed to update record {record_id} in {module_name}: {res.text}")

    def delete_record(self, module_name: str, record_id: str) -> bool:
        """
        Deletes a record from Zoho CRM.
        """
        res = self.request("DELETE", f"{module_name}/{record_id}")
        return res.status_code in [200, 204]

    def associate_email(self, account_id: str, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Safely associates an email interaction with an Account via /actions/associate_email.
        Guarantees zero outbound mail dispatch.
        """
        endpoint = f"Accounts/{account_id}/actions/associate_email"
        res = self.request("POST", endpoint, json_payload=email_data, suppress_trigger=True)
        if res.status_code in [200, 201]:
            return res.json()
        # Some accounts or scopes may return 202 or specific details
        return {"status_code": res.status_code, "response": res.text}
