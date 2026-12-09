"""
Zoho CRM (REST v7) and Zoho Books (v3) clients with OAuth refresh, retry/backoff,
per-record status inspection, and safe idempotent upsert/dedupe.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

from config import (
    ZOHO_ACCOUNTS,
    ZOHO_API,
    ZOHO_BOOKS_ORG_ID,
    ZOHO_CLIENT_ID,
    ZOHO_CLIENT_SECRET,
    ZOHO_REFRESH_TOKEN,
)

ZOHO_BOOKS_API = "https://www.zohoapis.com/books/v3"

logger = logging.getLogger("migration.zoho")

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class ZohoOAuthSession:
    """Manages Zoho OAuth access token refresh and HTTP retries."""

    def __init__(self) -> None:
        self.access_token: Optional[str] = None
        self.token_expires_at: float = 0.0
        self.session = requests.Session()

    def ensure_token(self, force_refresh: bool = False) -> str:
        """Refresh the Zoho OAuth access token if missing or near expiry."""
        if not force_refresh and self.access_token and time.time() < self.token_expires_at - 60:
            return self.access_token
        if not (ZOHO_CLIENT_ID and ZOHO_CLIENT_SECRET and ZOHO_REFRESH_TOKEN):
            raise RuntimeError(
                "Missing Zoho OAuth credentials (ZOHO_CLIENT_ID, ZOHO_CLIENT_SECRET, ZOHO_REFRESH_TOKEN)."
            )
        resp = self.session.post(
            f"{ZOHO_ACCOUNTS}/oauth/v2/token",
            data={
                "refresh_token": ZOHO_REFRESH_TOKEN,
                "client_id": ZOHO_CLIENT_ID,
                "client_secret": ZOHO_CLIENT_SECRET,
                "grant_type": "refresh_token",
            },
            timeout=30,
        )
        data = resp.json()
        if "access_token" not in data:
            raise RuntimeError(f"Zoho OAuth token refresh failed: {data}")
        self.access_token = data["access_token"]
        self.token_expires_at = time.time() + int(data.get("expires_in", 3600))
        return self.access_token

    def request(
        self,
        method: str,
        url: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        max_retries: int = 4,
    ) -> requests.Response:
        """Execute an HTTP request with Zoho auth header, 401 refresh, and 429/5xx backoff."""
        refreshed = False
        for attempt in range(max_retries + 1):
            token = self.ensure_token(force_refresh=False)
            headers = {"Authorization": f"Zoho-oauthtoken {token}"}
            resp = self.session.request(
                method, url, headers=headers, params=params, json=json_body, timeout=60
            )
            if resp.status_code == 401 and not refreshed:
                refreshed = True
                self.ensure_token(force_refresh=True)
                continue
            if resp.status_code in RETRYABLE_STATUS and attempt < max_retries:
                wait = min(2 ** attempt, 16)
                logger.warning(
                    "Zoho %s %s returned %s; retrying in %ss (attempt %s/%s)",
                    method,
                    url,
                    resp.status_code,
                    wait,
                    attempt + 1,
                    max_retries,
                )
                time.sleep(wait)
                continue
            return resp
        return resp  # pragma: no cover


class ZohoCRMClient:
    """Zoho CRM v7 client enforcing trigger=[] and per-record response checks."""

    def __init__(self, auth: Optional[ZohoOAuthSession] = None) -> None:
        self.auth = auth or ZohoOAuthSession()
        self.base = f"{ZOHO_API}/crm/v7"
        self._fields_cache: Dict[str, Dict[str, Dict[str, Any]]] = {}

    def get_module_fields(self, module: str) -> Dict[str, Dict[str, Any]]:
        """Fetch and cache Zoho CRM field metadata (api_name -> meta dict)."""
        if module in self._fields_cache:
            return self._fields_cache[module]
        resp = self.auth.request(
            "GET", f"{self.base}/settings/fields", params={"module": module}
        )
        if resp.status_code != 200:
            logger.warning("Could not fetch fields for %s: %s %s", module, resp.status_code, resp.text[:300])
            self._fields_cache[module] = {}
            return {}
        fields = {f["api_name"]: f for f in resp.json().get("fields", [])}
        self._fields_cache[module] = fields
        return fields

    def filter_known_fields(
        self, module: str, record: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], List[str]]:
        """
        Keep only fields that actually exist in the Zoho CRM module metadata
        (plus system keys like 'id' or 'Layout'), returning (filtered_record, dropped_keys).
        """
        fields_meta = self.get_module_fields(module)
        if not fields_meta:
            return dict(record), []
        filtered: Dict[str, Any] = {}
        dropped: List[str] = []
        for k, v in record.items():
            if k in ("id", "Layout") or k in fields_meta:
                filtered[k] = v
            else:
                dropped.append(k)
        return filtered, dropped

    def list_records(self, module: str, fields: str, max_pages: int = 10) -> List[Dict[str, Any]]:
        """Paginate GET /crm/v7/{module}?fields=... (works without ZohoCRM.coql.READ scope)."""
        out: List[Dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            resp = self.auth.request(
                "GET",
                f"{self.base}/{module}",
                params={"fields": fields, "per_page": 200, "page": page},
            )
            if resp.status_code == 204 or not resp.text.strip():
                break
            if resp.status_code != 200:
                raise RuntimeError(f"List {module} failed ({resp.status_code}): {resp.text[:500]}")
            body = resp.json()
            out.extend(body.get("data", []))
            if not body.get("info", {}).get("more_records"):
                break
        return out

    def search_records(self, module: str, criteria: str) -> List[Dict[str, Any]]:
        """Search records by criteria string; returns [] on 204 No Content."""
        resp = self.auth.request(
            "GET", f"{self.base}/{module}/search", params={"criteria": criteria}
        )
        if resp.status_code == 204 or not resp.text.strip():
            return []
        if resp.status_code != 200:
            raise RuntimeError(f"Search {module} failed ({resp.status_code}): {resp.text[:500]}")
        return resp.json().get("data", [])

    def get_related_notes(self, module: str, record_id: str) -> List[Dict[str, Any]]:
        """Fetch existing Notes attached to a parent record for idempotency."""
        resp = self.auth.request(
            "GET",
            f"{self.base}/{module}/{record_id}/Notes",
            params={"fields": "Note_Title,Note_Content"},
        )
        if resp.status_code == 204 or not resp.text.strip():
            return []
        if resp.status_code != 200:
            logger.warning("Failed to list Notes on %s/%s: %s", module, record_id, resp.text[:300])
            return []
        return resp.json().get("data", [])

    def _is_unique_field(self, module: str, field_api: str) -> bool:
        meta = self.get_module_fields(module).get(field_api, {})
        uniq = meta.get("unique")
        return bool(uniq and isinstance(uniq, dict) and ("case_sensitive" in uniq or "casesensitive" in uniq))

    def _find_existing_by_field(
        self, module: str, field_api: str, values: List[Any]
    ) -> Dict[str, str]:
        """Lookup existing Zoho record IDs by a dedupe field via Search API in batches of 10."""
        if not values:
            return {}
        fields_meta = self.get_module_fields(module)
        if field_api not in fields_meta:
            return {}
        mapping: Dict[str, str] = {}
        unique_vals = []
        seen = set()
        for v in values:
            if v is not None and str(v) != "" and str(v) not in seen:
                seen.add(str(v))
                unique_vals.append(str(v))
        # Zoho search criteria supports up to 10 OR clauses per request
        for i in range(0, len(unique_vals), 10):
            chunk = unique_vals[i : i + 10]
            clauses = [f"({field_api}:equals:{val})" for val in chunk]
            criteria = clauses[0] if len(clauses) == 1 else "(" + "or".join(clauses) + ")"
            try:
                rows = self.search_records(module, criteria)
                for row in rows:
                    val = row.get(field_api)
                    if val is not None:
                        mapping[str(val)] = str(row["id"])
            except Exception as exc:
                logger.warning("Search dedupe lookup failed on %s.%s: %s", module, field_api, exc)
        return mapping

    def _inspect_write_response(
        self, module: str, action: str, resp: requests.Response, payloads: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Inspect every item in Zoho CRM write response; HTTP 200 can contain per-record failures."""
        created: List[str] = []
        updated: List[str] = []
        errors: List[Dict[str, Any]] = []
        if resp.status_code not in (200, 201, 202):
            raise RuntimeError(f"Zoho {action} {module} HTTP {resp.status_code}: {resp.text[:800]}")
        body = resp.json()
        items = body.get("data", [])
        for idx, item in enumerate(items):
            status = item.get("status")
            code = item.get("code")
            details = item.get("details", {})
            rec_id = str(details.get("id", "")) if details.get("id") else ""
            if status == "success" or code == "SUCCESS":
                if item.get("action") == "update" or action == "PUT":
                    updated.append(rec_id)
                else:
                    created.append(rec_id)
            else:
                errors.append(
                    {
                        "index": idx,
                        "code": code,
                        "message": item.get("message"),
                        "details": details,
                        "payload_preview": {
                            k: payloads[idx].get(k)
                            for k in list(payloads[idx].keys())[:6]
                        }
                        if idx < len(payloads)
                        else {},
                    }
                )
        return {"created": created, "updated": updated, "errors": errors, "raw": items}

    def upsert_records(
        self,
        module: str,
        records: List[Dict[str, Any]],
        *,
        duplicate_check_fields: Optional[List[str]] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """
        Idempotent upsert into Zoho CRM with trigger=[] enforced.
        If Zoho does not mark duplicate_check_fields[0] as unique in Setup,
        falls back to COQL pre-check + PUT (existing) / POST (new) so reruns never duplicate.
        """
        if not records:
            return {"created": [], "updated": [], "errors": [], "id_map": {}}

        cleaned_records: List[Dict[str, Any]] = []
        dropped_union: set[str] = set()
        for rec in records:
            cleaned, dropped = self.filter_known_fields(module, rec)
            cleaned_records.append(cleaned)
            dropped_union.update(dropped)
        if dropped_union:
            logger.info("Module %s: stripped non-existent CRM fields %s", module, sorted(dropped_union))

        if dry_run:
            return {
                "dry_run": True,
                "module": module,
                "count": len(cleaned_records),
                "duplicate_check_fields": duplicate_check_fields or [],
                "dropped_fields": sorted(dropped_union),
                "created": [],
                "updated": [],
                "errors": [],
                "id_map": {},
            }

        dedupe_field = duplicate_check_fields[0] if duplicate_check_fields else None
        can_native_upsert = bool(
            duplicate_check_fields
            and all(self._is_unique_field(module, f) for f in duplicate_check_fields)
        )

        created_all: List[str] = []
        updated_all: List[str] = []
        errors_all: List[Dict[str, Any]] = []
        id_map: Dict[str, str] = {}

        if can_native_upsert:
            for i in range(0, len(cleaned_records), 100):
                batch = cleaned_records[i : i + 100]
                body = {
                    "data": batch,
                    "duplicate_check_fields": duplicate_check_fields,
                    "trigger": [],
                }
                resp = self.auth.request("POST", f"{self.base}/{module}/upsert", json_body=body)
                res = self._inspect_write_response(module, "UPSERT", resp, batch)
                created_all.extend(res["created"])
                updated_all.extend(res["updated"])
                errors_all.extend(res["errors"])
                for idx, item in enumerate(res["raw"]):
                    rid = str(item.get("details", {}).get("id", ""))
                    if rid and dedupe_field and batch[idx].get(dedupe_field) is not None:
                        id_map[str(batch[idx][dedupe_field])] = rid
        else:
            existing_map: Dict[str, str] = {}
            if dedupe_field:
                vals = [r.get(dedupe_field) for r in cleaned_records if r.get(dedupe_field) is not None]
                existing_map = self._find_existing_by_field(module, dedupe_field, vals)

            fields_meta = self.get_module_fields(module)
            skip_on_put = {
                k for k, v in fields_meta.items()
                if v.get("data_type") in ("multiselectlookup", "subform")
            }
            to_update: List[Dict[str, Any]] = []
            to_create: List[Dict[str, Any]] = []
            for r in cleaned_records:
                k = str(r.get(dedupe_field)) if dedupe_field and r.get(dedupe_field) is not None else ""
                if k and k in existing_map:
                    # Omit multiselectlookup & subforms on PUT so Zoho doesn't duplicate rows/links
                    upd = {fk: fv for fk, fv in r.items() if fk not in skip_on_put}
                    upd["id"] = existing_map[k]
                    to_update.append(upd)
                else:
                    to_create.append(r)

            for i in range(0, len(to_update), 100):
                batch = to_update[i : i + 100]
                resp = self.auth.request(
                    "PUT", f"{self.base}/{module}", json_body={"data": batch, "trigger": []}
                )
                res = self._inspect_write_response(module, "PUT", resp, batch)
                updated_all.extend(res["updated"])
                errors_all.extend(res["errors"])
                for idx, item in enumerate(res["raw"]):
                    rid = str(item.get("details", {}).get("id", batch[idx].get("id", "")))
                    if rid and dedupe_field and batch[idx].get(dedupe_field) is not None:
                        id_map[str(batch[idx][dedupe_field])] = rid

            for i in range(0, len(to_create), 100):
                batch = to_create[i : i + 100]
                resp = self.auth.request(
                    "POST", f"{self.base}/{module}", json_body={"data": batch, "trigger": []}
                )
                res = self._inspect_write_response(module, "POST", resp, batch)
                created_all.extend(res["created"])
                errors_all.extend(res["errors"])
                for idx, item in enumerate(res["raw"]):
                    rid = str(item.get("details", {}).get("id", ""))
                    if rid and dedupe_field and batch[idx].get(dedupe_field) is not None:
                        id_map[str(batch[idx][dedupe_field])] = rid

        return {
            "created": created_all,
            "updated": updated_all,
            "errors": errors_all,
            "id_map": id_map,
        }

    def sync_account_notes(
        self,
        account_id: str,
        notes: List[Dict[str, Any]],
        *,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """Create Notes under an Account idempotently using [NS_Note_ID:<id>] marker."""
        if not notes:
            return {"created": [], "skipped_existing": 0, "errors": []}
        if dry_run:
            return {
                "dry_run": True,
                "module": "Notes",
                "count": len(notes),
                "created": [],
                "skipped_existing": 0,
                "errors": [],
            }

        existing = self.get_related_notes("Accounts", account_id)
        existing_markers: set[str] = set()
        for ex in existing:
            content = f"{ex.get('Note_Title', '')}\n{ex.get('Note_Content', '')}"
            for line in content.splitlines():
                if "[NS_Note_ID:" in line:
                    existing_markers.add(line.strip())

        to_create: List[Dict[str, Any]] = []
        skipped = 0
        for n in notes:
            ns_id = n.get("_ns_note_id")
            marker = f"[NS_Note_ID:{ns_id}]"
            if any(marker in m for m in existing_markers):
                skipped += 1
                continue
            payload = {k: v for k, v in n.items() if not k.startswith("_")}
            to_create.append(payload)

        if not to_create:
            return {"created": [], "skipped_existing": skipped, "errors": []}

        resp = self.auth.request(
            "POST",
            f"{self.base}/Accounts/{account_id}/Notes",
            json_body={"data": to_create, "trigger": []},
        )
        res = self._inspect_write_response("Notes", "POST", resp, to_create)
        res["skipped_existing"] = skipped
        return res


class ZohoBooksClient:
    """Optional Zoho Books (Zoho Finance) v3 client for unified financial docs in CRM."""

    def __init__(self, auth: Optional[ZohoOAuthSession] = None, org_id: str = ZOHO_BOOKS_ORG_ID) -> None:
        self.auth = auth or ZohoOAuthSession()
        self.base = ZOHO_BOOKS_API
        self.org_id = org_id

    def _params(self, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        p = {"organization_id": self.org_id}
        if extra:
            p.update(extra)
        return p

    def _req(self, method: str, path: str, *, params: Optional[Dict[str, Any]] = None, json_body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        resp = self.auth.request(method, f"{self.base}/{path.lstrip('/')}", params=self._params(params), json_body=json_body)
        data = resp.json() if resp.text.strip() else {}
        if resp.status_code not in (200, 201) or data.get("code", 0) != 0:
            raise RuntimeError(f"Zoho Books {method} {path} failed ({resp.status_code}): {data}")
        return data

    def find_or_create_customer(self, name: str, email: str, zcrm_account_id: Optional[str] = None, dry_run: bool = False) -> Optional[str]:
        if dry_run:
            return None
        res = self._req("GET", "contacts", params={"contact_name": name})
        for c in res.get("contacts", []):
            if c.get("contact_name") == name:
                return str(c["contact_id"])
        if email:
            res2 = self._req("GET", "contacts", params={"email": email})
            for c in res2.get("contacts", []):
                return str(c["contact_id"])
        payload: Dict[str, Any] = {
            "contact_name": name,
            "contact_type": "customer",
        }
        if email:
            payload["contact_persons"] = [{"email": email, "is_primary_contact": True}]
        if zcrm_account_id:
            payload["zcrm_account_id"] = zcrm_account_id
        created = self._req("POST", "contacts", json_body=payload)
        return str(created["contact"]["contact_id"])

    def list_items_map(self) -> Dict[str, str]:
        """Return {sku_or_name: item_id} across Zoho Books items (first 200)."""
        res = self._req("GET", "items", params={"per_page": 200})
        out: Dict[str, str] = {}
        for it in res.get("items", []):
            if it.get("sku"):
                out[str(it["sku"])] = str(it["item_id"])
            if it.get("name"):
                out[str(it["name"])] = str(it["item_id"])
        return out

    def create_salesorder(self, payload: Dict[str, Any], dry_run: bool = False) -> Optional[str]:
        if dry_run:
            return None
        # Dedupe by reference_number or salesorder_number
        ref = payload.get("reference_number") or payload.get("salesorder_number")
        if ref:
            existing = self._req("GET", "salesorders", params={"reference_number": ref}).get("salesorders", [])
            if existing:
                return str(existing[0]["salesorder_id"])
        created = self._req("POST", "salesorders", json_body=payload)
        return str(created["salesorder"]["salesorder_id"])

    def create_invoice(self, payload: Dict[str, Any], dry_run: bool = False) -> Optional[str]:
        if dry_run:
            return None
        ref = payload.get("reference_number") or payload.get("invoice_number")
        if ref:
            existing = self._req("GET", "invoices", params={"reference_number": ref}).get("invoices", [])
            if existing:
                return str(existing[0]["invoice_id"])
        created = self._req("POST", "invoices", json_body=payload)
        return str(created["invoice"]["invoice_id"])

    def create_customer_payment(self, payload: Dict[str, Any], dry_run: bool = False) -> Optional[str]:
        if dry_run:
            return None
        ref = payload.get("reference_number")
        if ref:
            existing = self._req("GET", "customerpayments", params={"reference_number": ref}).get("customerpayments", [])
            if existing:
                return str(existing[0]["payment_id"])
        created = self._req("POST", "customerpayments", json_body=payload)
        return str(created["payment"]["payment_id"])

    def create_creditnote(self, payload: Dict[str, Any], dry_run: bool = False) -> Optional[str]:
        if dry_run:
            return None
        ref = payload.get("reference_number") or payload.get("creditnote_number")
        if ref:
            existing = self._req("GET", "creditnotes", params={"reference_number": ref}).get("creditnotes", [])
            if existing:
                return str(existing[0]["creditnote_id"])
        created = self._req("POST", "creditnotes", json_body=payload)
        return str(created["creditnote"]["creditnote_id"])
