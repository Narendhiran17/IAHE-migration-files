"""
NetSuite Customer to Zoho CRM Primary Contact Transformer.
Maps customer demographic details to the Primary Contact record linked to the Zoho CRM Account.
"""
from typing import Dict, Any
from config.constants import TAG_TEST
from safeguards.email_guard import EmailGuard

def transform_customer_to_contact_payload(ns_rec: Dict[str, Any], account_id: str) -> Dict[str, Any]:
    cid = ns_rec.get("id")
    entityid = str(ns_rec.get("entityid") or cid).strip()
    fname = (ns_rec.get("firstname") or "").strip()
    lname = (ns_rec.get("lastname") or "Customer").strip()
    raw_email = ns_rec.get("email")
    safe_email = EmailGuard.sanitize_email(raw_email, entity_id=entityid)
    phone = str(ns_rec.get("phone") or "555-0100").strip()

    return {
        "First_Name": fname,
        "Last_Name": lname,
        "Email": safe_email,
        "Phone": phone,
        "Account_Name": {"id": account_id},
        "Tag": TAG_TEST,
        "Description": f"TEST_RECORD: Primary Contact for NetSuite Entity #{entityid} (Internal ID: {cid})"
    }
