"""
Strict Field-Level Differencer for NetSuite -> Zoho CRM CDC.
Compares 14 mapped customer fields and produces a sparse PATCH payload
containing ONLY changed fields (never inserts, never touches unchanged fields).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

# 14 mapped NetSuite customer columns -> Zoho CRM Accounts API field names
CDC_FIELD_MAP: Dict[str, str] = {
    "firstname": "First_Name",
    "middlename": "Middle_Name",
    "lastname": "Books_Last_Name",
    "custentity_nickname": "Nickname",
    "email": "Email",
    "phone": "Phone",
    "mobilephone": "Mobile_Phone",
    "homephone": "Home_Phone",
    "fax": "Fax",
    "url": "Website1",
    "custentity_professional_title": "Professional_Title3",
    "altname": "Alt_Name",
    "comments": "Registration_Information",
    "isinactive": "Show_Netsuite",
}

NS_CDC_COLUMNS = [
    "id",
    "entityid",
    "entitytitle",
    "firstname",
    "middlename",
    "lastname",
    "custentity_nickname",
    "email",
    "phone",
    "mobilephone",
    "homephone",
    "fax",
    "url",
    "custentity_professional_title",
    "altname",
    "comments",
    "isinactive",
    "datecreated",
    "lastmodifieddate",
]


def _norm(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def compute_field_diff(
    ns_record: Dict[str, Any],
    zoho_record: Dict[str, Any],
    allowed_zoho_fields: Optional[Set[str]] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """
    Compare NetSuite record vs existing Zoho CRM Account field-by-field.
    Returns (patch_payload, diff_log) where patch_payload contains ONLY changed fields.
    """
    patch: Dict[str, Any] = {}
    diffs: List[Dict[str, str]] = []

    for ns_col, zoho_api in CDC_FIELD_MAP.items():
        if allowed_zoho_fields is not None and zoho_api not in allowed_zoho_fields:
            continue

        raw_ns = ns_record.get(ns_col)
        if ns_col == "isinactive":
            # NetSuite isinactive='F' -> Show_Netsuite=True; 'T' -> False
            ns_bool = str(raw_ns or "F").upper() != "T"
            z_bool = bool(zoho_record.get(zoho_api))
            if ns_bool != z_bool:
                patch[zoho_api] = ns_bool
                diffs.append({"field": zoho_api, "old": str(z_bool), "new": str(ns_bool)})
            continue

        ns_val = _norm(raw_ns)
        if ns_col == "comments":
            ns_val = ns_val[:250]
        z_val = _norm(zoho_record.get(zoho_api))

        # Handle sinkhole test emails in Zoho sandbox/test records without false positives
        if ns_col == "email" and "@iahe.test" in z_val.lower() and "@" in ns_val:
            continue

        if ns_val != z_val and ns_val != "":
            patch[zoho_api] = raw_ns if ns_col != "comments" else ns_val
            diffs.append({"field": zoho_api, "old": z_val or "(empty)", "new": ns_val})

    return patch, diffs
