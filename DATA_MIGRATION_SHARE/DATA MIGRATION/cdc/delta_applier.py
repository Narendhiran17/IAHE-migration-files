"""
Delta Applier for Incremental Zoho CRM Synchronization.
Applies change-set payloads to Zoho CRM with selective PATCH semantics,
preserving unaffected fields, existing subforms, and preventing record duplication.
"""
from typing import Dict, Any, Optional, Tuple
from connectors.zoho_crm import ZohoCRMClient
from safeguards.email_guard import EmailGuard
from config.constants import TAG_TEST

class DeltaApplier:
    """
    Synchronizes NetSuite delta changes into Zoho CRM incrementally.
    """
    def __init__(self, crm_client: Optional[ZohoCRMClient] = None):
        self.crm = crm_client or ZohoCRMClient()

    def build_selective_patch_payload(self, delta_rec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Builds a sparse PATCH payload containing only the modified/known fields,
        leaving unaffected fields in Zoho CRM completely untouched.
        """
        cid = delta_rec.get("id")
        entityid = str(delta_rec.get("entityid") or cid or "").strip()

        fname = (delta_rec.get("firstname") or "").strip()
        lname = (delta_rec.get("lastname") or "").strip()
        raw_alt = delta_rec.get("altname")
        altname = raw_alt.strip() if isinstance(raw_alt, str) else ""

        full_name = f"{fname} {lname}".strip()
        display_name = full_name or altname

        patch: Dict[str, Any] = {
            "Tag": TAG_TEST,
        }
        if cid is not None:
            patch["Internal_ID"] = str(cid)
        if entityid:
            patch["Net_Suite_ID"] = str(entityid)

        # Only include Account_Name if firstname, lastname, or altname are present and non-empty
        if display_name:
            patch["Account_Name"] = f"{entityid} - {display_name}" if entityid else display_name

        if fname:
            patch["First_Name"] = fname
        if lname:
            patch["Books_Last_Name"] = lname
        if altname:
            patch["Alt_Name"] = altname

        # Only include Email if "email" is present in delta_rec and not None
        if "email" in delta_rec and delta_rec["email"] is not None:
            raw_email = str(delta_rec["email"]).strip()
            if raw_email:
                safe_email = EmailGuard.sanitize_email(raw_email, entity_id=entityid)
                patch["Email"] = safe_email
        if delta_rec.get("phone"):
            patch["Phone"] = str(delta_rec["phone"]).strip()
        if delta_rec.get("mobilephone"):
            patch["Mobile_Phone"] = str(delta_rec["mobilephone"]).strip()
        if delta_rec.get("custentity_nickname"):
            patch["Nickname"] = str(delta_rec["custentity_nickname"]).strip()
        if delta_rec.get("custentity_professional_title"):
            patch["Professional_Title3"] = str(delta_rec["custentity_professional_title"]).strip()
        if delta_rec.get("custentity_website"):
            patch["Website1"] = str(delta_rec["custentity_website"]).strip()
        if delta_rec.get("comments"):
            patch["Registration_Information"] = str(delta_rec["comments"]).strip()[:250]

        return patch

    def apply_customer_delta(self, delta_rec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Applies a single customer delta to Zoho CRM.
        """
        cid = delta_rec.get("id")
        entityid = str(delta_rec.get("entityid") or cid).strip()
        raw_email = delta_rec.get("email")

        # 1. Search for existing account to avoid duplicates
        existing = self.crm.search_account(email=raw_email, internal_id=str(cid), entity_id=entityid)
        patch_payload = self.build_selective_patch_payload(delta_rec)

        if existing:
            zid = str(existing["id"])
            body = {"data": [patch_payload], "trigger": []}
            res = self.crm.request("PUT", f"Accounts/{zid}", json_payload=body)
            if res.status_code in [200, 201]:
                return {
                    "entity_id": entityid,
                    "internal_id": str(cid),
                    "zoho_id": zid,
                    "action": "UPDATED",
                    "status": "success",
                    "fields_patched": list(patch_payload.keys())
                }
            return {
                "entity_id": entityid,
                "internal_id": str(cid),
                "zoho_id": zid,
                "action": "UPDATE_FAILED",
                "status": "error",
                "error": res.text
            }
        else:
            # Create new record (fallback for mandatory Account_Name on POST)
            if "Account_Name" not in patch_payload:
                patch_payload["Account_Name"] = f"{entityid} - Customer {entityid}" if entityid else "New NetSuite Customer"
            body = {"data": [patch_payload], "trigger": []}
            res = self.crm.request("POST", "Accounts", json_payload=body)
            if res.status_code in [200, 201]:
                data = res.json()
                new_zid = str(data["data"][0]["details"]["id"])
                return {
                    "entity_id": entityid,
                    "internal_id": str(cid),
                    "zoho_id": new_zid,
                    "action": "CREATED",
                    "status": "success",
                    "fields_patched": list(patch_payload.keys())
                }
            return {
                "entity_id": entityid,
                "internal_id": str(cid),
                "action": "CREATE_FAILED",
                "status": "error",
                "error": res.text
            }
