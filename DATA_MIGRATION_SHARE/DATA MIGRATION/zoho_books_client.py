import os
import sys
import json
import requests
import time

try:
    from .zoho_crm_client import ZohoCRMClient
except ImportError:
    from zoho_crm_client import ZohoCRMClient

ZOHO_BOOKS_ORG_ID = "926861038"

class ZohoBooksClient:
    def __init__(self, org_id=ZOHO_BOOKS_ORG_ID):
        self.org_id = org_id
        self.crm_client = ZohoCRMClient()
        self.base_url = "https://www.zohoapis.com/books/v3"

    def get_headers(self):
        token = self.crm_client.get_access_token()
        return {
            "Authorization": f"Zoho-oauthtoken {token}",
            "Content-Type": "application/json"
        }

    def request(self, method, endpoint, json_payload=None, params=None, retries=3):
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        if params is None:
            params = {}
        params["organization_id"] = self.org_id

        for attempt in range(retries):
            headers = self.get_headers()
            try:
                res = requests.request(method, url, headers=headers, json=json_payload, params=params, timeout=20)
                if res.status_code == 401:
                    print(f"[*] Books token expired. Refreshing token (attempt {attempt+1}/{retries})...")
                    self.crm_client.refresh_access_token()
                    continue
                if res.status_code == 429:
                    print(f"[*] Books rate limit encountered (429). Retrying in 2s...")
                    time.sleep(2)
                    continue
                return res
            except requests.exceptions.RequestException as e:
                if attempt == retries - 1:
                    raise e
                time.sleep(1)
        return None

    def find_contact_by_entity_id(self, entity_id):
        """
        Finds a customer contact in Zoho Books by NetSuite Entity ID (e.g. '202047').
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

    def get_existing_invoices_for_customer(self, customer_id):
        """
        Fetches all invoices in Zoho Books for a customer ID.
        """
        res = self.request("GET", "invoices", params={"customer_id": str(customer_id)})
        if res and res.status_code == 200:
            return res.json().get("invoices", [])
        return []

    def create_invoice(self, invoice_payload):
        """
        Creates an invoice in Zoho Books.
        """
        res = self.request("POST", "invoices", json_payload=invoice_payload)
        return res
