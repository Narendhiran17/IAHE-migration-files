"""
Zoho CRM API Client.
Provides OAuth2 token management, rate-limiting, and CRUD operations across
Accounts, Contacts, Classes_Taken, Future_Class_Registration, Invoices, Notes, and PEI_Notes.
"""
import os
import json
import time
import requests
try:
    from .config import (
        ZOHO_CLIENT_ID,
        ZOHO_CLIENT_SECRET,
        ZOHO_REFRESH_TOKEN,
        ZOHO_API_DOMAIN,
        ZOHO_TOKENS_CACHE_FILE
    )
except ImportError:
    from config import (
        ZOHO_CLIENT_ID,
        ZOHO_CLIENT_SECRET,
        ZOHO_REFRESH_TOKEN,
        ZOHO_API_DOMAIN,
        ZOHO_TOKENS_CACHE_FILE
    )

class ZohoCRMClient:
    def __init__(self):
        self.client_id = ZOHO_CLIENT_ID
        self.client_secret = ZOHO_CLIENT_SECRET
        self.refresh_token = ZOHO_REFRESH_TOKEN
        self.api_domain = ZOHO_API_DOMAIN
        self.token_file = ZOHO_TOKENS_CACHE_FILE
        self.access_token = None
        self._class_codes_cache = None

    def get_access_token(self, force_refresh=False):
        """
        Retrieves a valid access token. Reads from cache or refreshes from Zoho Accounts.
        """
        if not force_refresh and self.access_token:
            return self.access_token

        # Check existing token cache file
        if not force_refresh and os.path.exists(self.token_file):
            try:
                with open(self.token_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if data.get("access_token"):
                        self.access_token = data["access_token"]
                        return self.access_token
            except Exception:
                pass

        # Fallback to parent zoho_tokens.json if exists
        parent_token_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "zoho_tokens.json")
        if not force_refresh and os.path.exists(parent_token_file):
            try:
                with open(parent_token_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if data.get("access_token"):
                        self.access_token = data["access_token"]
                        return self.access_token
            except Exception:
                pass

        # Refresh token via Zoho OAuth API
        return self.refresh_access_token()

    def refresh_access_token(self):
        url = "https://accounts.zoho.com/oauth/v2/token"
        params = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": self.refresh_token,
            "grant_type": "refresh_token"
        }
        res = requests.post(url, data=params, timeout=15)
        res_data = res.json()
        if "access_token" in res_data:
            self.access_token = res_data["access_token"]
            cache_payload = {
                "access_token": self.access_token,
                "refresh_token": self.refresh_token,
                "updated_at": time.time()
            }
            with open(self.token_file, "w", encoding="utf-8") as f:
                json.dump(cache_payload, f, indent=2)
            return self.access_token
        raise RuntimeError(f"Failed to refresh Zoho CRM access token: {res.text}")

    def get_headers(self):
        token = self.get_access_token()
        return {
            "Authorization": f"Zoho-oauthtoken {token}",
            "Content-Type": "application/json"
        }

    def request(self, method, endpoint, json_payload=None, params=None, retries=3):
        """
        Executes an HTTP request to Zoho CRM API with automatic token refresh and rate limit retries.
        """
        url = f"{self.api_domain}/crm/v2/{endpoint.lstrip('/')}"
        headers = self.get_headers()

        for attempt in range(retries):
            try:
                res = requests.request(method, url, headers=headers, json=json_payload, params=params, timeout=20)
                
                # Check for token expiration
                if res.status_code == 401:
                    print(f"[*] Access token expired. Refreshing token (attempt {attempt+1}/{retries})...")
                    self.refresh_access_token()
                    headers = self.get_headers()
                    continue

                # Check for rate limiting
                if res.status_code == 429:
                    print(f"[*] Rate limit encountered (429). Backing off for 2 seconds...")
                    time.sleep(2)
                    continue

                return res
            except requests.exceptions.RequestException as e:
                if attempt == retries - 1:
                    raise e
                time.sleep(1)

        return None

    def get_class_codes(self):
        """
        Fetches and caches all Class_Codes from Zoho CRM.
        Returns a mapping: { "CS1": "742288100000...", "SER1": "..." }
        """
        if self._class_codes_cache:
            return self._class_codes_cache

        cache_path = os.path.join(os.path.dirname(__file__), "all_crm_class_codes.json")
        if os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    self._class_codes_cache = json.load(f)
                    if self._class_codes_cache:
                        return self._class_codes_cache
            except Exception:
                pass

        # Fetch from Zoho CRM
        code_map = {}
        page = 1
        more_records = True
        while more_records:
            res = self.request("GET", f"Class_Codes?fields=Name,id&per_page=200&page={page}")
            if res and res.status_code == 200:
                data = res.json().get("data", [])
                for item in data:
                    name = item.get("Name", "").strip()
                    cid = item.get("id")
                    if name and cid:
                        code_map[name] = cid
                info = res.json().get("info", {})
                more_records = info.get("more_records", False)
                page += 1
            else:
                break

        if code_map:
            self._class_codes_cache = code_map
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(code_map, f, indent=2)

        return code_map

    def search_account(self, email=None, internal_id=None, entity_id=None):
        """
        Searches for an existing Account by email or criteria.
        Returns the Account record dict or None.
        """
        if email:
            res = self.request("GET", f"Accounts/search?email={email}")
            if res and res.status_code == 200:
                data = res.json().get("data")
                if data:
                    return data[0]

        if internal_id:
            res = self.request("GET", f"Accounts/search?criteria=(Internal_ID:equals:{internal_id})")
            if res and res.status_code == 200:
                data = res.json().get("data")
                if data:
                    return data[0]

        if entity_id:
            res = self.request("GET", f"Accounts/search?criteria=(CRM_Employee_Record_ID:equals:{entity_id})")
            if res and res.status_code == 200:
                data = res.json().get("data")
                if data:
                    return data[0]

        return None

    def upsert_account(self, payload, email=None, internal_id=None, entity_id=None):
        """
        Updates an existing Account if found, or creates a new Account.
        Returns (account_id, is_updated)
        """
        existing = self.search_account(email=email, internal_id=internal_id, entity_id=entity_id)
        if existing:
            zid = existing["id"]
            res = self.request("PUT", f"Accounts/{zid}", json_payload={"data": [payload]})
            if res and res.status_code in [200, 201]:
                return zid, True
            else:
                err_msg = res.text if res else "No response"
                raise RuntimeError(f"Error updating Account {zid}: {err_msg}")
        else:
            res = self.request("POST", "Accounts", json_payload={"data": [payload]})
            if res and res.status_code in [200, 201]:
                zid = res.json()["data"][0]["details"]["id"]
                return zid, False
            else:
                err_msg = res.text if res else "No response"
                raise RuntimeError(f"Error creating Account: {err_msg}")

    def upsert_contact(self, payload, email):
        """
        Updates existing Contact by email or creates a new one.
        """
        res = self.request("GET", f"Contacts/search?email={email}")
        if res and res.status_code == 200 and res.json().get("data"):
            cid = res.json()["data"][0]["id"]
            self.request("PUT", f"Contacts/{cid}", json_payload={"data": [payload]})
            return cid, True
        else:
            res_c = self.request("POST", "Contacts", json_payload={"data": [payload]})
            if res_c and res_c.status_code in [200, 201]:
                cid = res_c.json()["data"][0]["details"]["id"]
                return cid, False
            return None, False

    def get_account_related_records(self, account_id, related_list_api_name):
        """
        Fetches related records for an account (e.g. 'Classes_Taken', 'Invoices', 'Notes').
        """
        res = self.request("GET", f"Accounts/{account_id}/{related_list_api_name}")
        if res and res.status_code == 200:
            return res.json().get("data", [])
        return []

    def create_record(self, module_name, payload):
        """
        Creates a record in the specified module.
        """
        res = self.request("POST", module_name, json_payload={"data": [payload]})
        if res and res.status_code in [200, 201]:
            data = res.json().get("data", [])
            if data and data[0].get("status") == "success":
                return data[0]["details"]["id"]
            elif data and data[0].get("status") == "error":
                raise RuntimeError(f"CRM Error in {module_name}: {data[0]}")
        raise RuntimeError(f"Failed to create record in {module_name}: {res.text if res else 'No response'}")

    def delete_record(self, module_name, record_id):
        """
        Deletes a record from the specified module.
        """
        res = self.request("DELETE", f"{module_name}/{record_id}")
        if res and res.status_code in [200, 201]:
            return True
        return False

