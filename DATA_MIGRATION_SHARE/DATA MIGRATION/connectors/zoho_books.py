"""
Zoho Books API Connector.
Mirrors invoices and line items into Zoho Books while capturing performance telemetry.
"""
import time
from typing import Dict, List, Any, Optional

import requests

from .zoho_crm import ZohoCRMClient
from config.settings import ZOHO_BOOKS_ORG_ID
from benchmarking.telemetry import get_telemetry
from safeguards.email_guard import EmailGuard


class ZohoBooksClient:
    """
    Connects to Zoho Books REST API v3.
    """
    def __init__(self, org_id: str = ZOHO_BOOKS_ORG_ID, crm_client: ZohoCRMClient = None):
        self.org_id = org_id or "926861038"
        self.crm_client = crm_client or ZohoCRMClient()
        self.base_url = "https://www.zohoapis.com/books/v3"
        self.telemetry = get_telemetry()

    def request(self, method: str, endpoint: str, json_payload: Any = None,
                params: Dict[str, Any] = None, retries: int = 3) -> Optional[requests.Response]:
        # Enforce outbound email safety across all Zoho Books API calls
        EmailGuard.validate_api_request(method, endpoint)

        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        if params is None:
            params = {}
        if "organization_id" not in params:
            params["organization_id"] = self.org_id

        for attempt in range(retries):
            if not self.crm_client.access_token:
                self.crm_client.refresh_access_token()

            headers = {
                "Authorization": f"Zoho-oauthtoken {self.crm_client.access_token}",
                "Content-Type": "application/json"
            }

            start = time.perf_counter()
            try:
                res = requests.request(method, url, headers=headers, json=json_payload, params=params, timeout=20)
                elapsed = time.perf_counter() - start
                self.telemetry.record_zoho_books_call(method, endpoint, elapsed, res.status_code)

                if res.status_code == 401:
                    self.crm_client.refresh_access_token()
                    continue
                if res.status_code == 429:
                    time.sleep(2)
                    continue
                return res
            except requests.exceptions.RequestException as e:
                elapsed = time.perf_counter() - start
                self.telemetry.record_zoho_books_call(method, endpoint, elapsed, 599)
                if attempt == retries - 1:
                    raise e
                time.sleep(1)
        return None

    def find_contact_by_entity_id(self, entity_id: str) -> Optional[Dict[str, Any]]:
        """
        Finds a customer contact in Zoho Books by NetSuite Entity ID (e.g. '3458').
        """
        res = self.request("GET", "contacts", params={"search_text": str(entity_id)})
        if res and res.status_code == 200:
            contacts = res.json().get("contacts", [])
            for c in contacts:
                if str(entity_id) in c.get("contact_name", ""):
                    return c
            if contacts:
                return contacts[0]
        return None

    def get_existing_invoices_for_customer(self, customer_id: str) -> List[Dict[str, Any]]:
        """
        Fetches all invoices in Zoho Books for a customer ID.
        """
        res = self.request("GET", "invoices", params={"customer_id": str(customer_id)})
        if res and res.status_code == 200:
            return res.json().get("invoices", [])
        return []

    def create_invoice(self, invoice_payload: Dict[str, Any]) -> Optional[requests.Response]:
        """
        Creates an invoice in Zoho Books.
        """
        return self.request("POST", "invoices?ignore_auto_number_generation=true", json_payload=invoice_payload)
