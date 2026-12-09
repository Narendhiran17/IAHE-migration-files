"""
True Field-Level Change Data Capture (CDC) Differencer.
Compares NetSuite values against existing Zoho CRM values field-by-field.
Extracts and pushes ONLY fields whose values actually changed.
"""
from typing import Dict, Any, List, Tuple

class FieldDifferencer:
    """
    Computes exact field-level diffs between NetSuite delta rows and current Zoho CRM account records.
    """
    
    # Mapping of NetSuite fields to Zoho CRM API field names
    FIELD_MAP = {
        "firstname": "First_Name",
        "lastname": "Books_Last_Name",
        "altname": "Alt_Name",
        "email": "Email",
        "phone": "Phone",
        "mobilephone": "Mobile_Phone",
        "custentity_nickname": "Nickname",
        "custentity_professional_title": "Professional_Title3",
        "custentity_website": "Website1",
        "comments": "Registration_Information",
    }

    @staticmethod
    def normalize_value(val: Any) -> str:
        """Normalizes strings and numbers for clean comparison."""
        if val is None:
            return ""
        s = str(val).strip()
        # Clean phone punctuation for comparison if needed
        return s

    @classmethod
    def compute_field_diff(cls, ns_record: Dict[str, Any], zoho_record: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Returns:
            patch_payload: Dict containing only changed fields + necessary metadata (Tag, Internal_ID)
            diff_log: List of detailed change descriptions (field, old_val, new_val)
        """
        diff_log = []
        changed_fields = {}

        # 1. Compare core demographic & contact fields
        for ns_key, zoho_key in cls.FIELD_MAP.items():
            ns_val = cls.normalize_value(ns_record.get(ns_key))
            # Truncate comments as Zoho registration information is max 250
            if ns_key == "comments":
                ns_val = ns_val[:250]

            zoho_val = cls.normalize_value(zoho_record.get(zoho_key))

            # Special case for email comparison (sanitized vs raw)
            if ns_key == "email":
                # If zoho email contains iahe.test sinkhole, compare prefix
                if "@" in ns_val and "@" in zoho_val:
                    if ns_val.split("@")[0].lower() == zoho_val.split("@")[0].lower():
                        continue

            if ns_val != zoho_val:
                diff_log.append({
                    "field": zoho_key,
                    "old_value": zoho_val or "(Empty)",
                    "new_value": ns_val or "(Empty)"
                })
                changed_fields[zoho_key] = ns_record.get(ns_key)

        # 2. Compare Account Name
        entityid = str(ns_record.get("entityid") or "").strip()
        fname = (ns_record.get("firstname") or "").strip()
        lname = (ns_record.get("lastname") or "").strip()
        full_name = f"{fname} {lname}".strip() or (ns_record.get("altname") or "").strip()
        expected_acc_name = f"{entityid} - {full_name}" if entityid else full_name

        current_acc_name = cls.normalize_value(zoho_record.get("Account_Name"))
        if expected_acc_name and expected_acc_name != current_acc_name:
            diff_log.append({
                "field": "Account_Name",
                "old_value": current_acc_name,
                "new_value": expected_acc_name
            })
            changed_fields["Account_Name"] = expected_acc_name

        # 3. Always include tagging and system keys if any real field changed
        if changed_fields:
            patch_payload = {
                "Tag": [{"name": "TEST_RECORD"}],
                "Internal_ID": str(ns_record.get("id")),
                "Net_Suite_ID": entityid,
                **changed_fields
            }
        else:
            patch_payload = {}

        return patch_payload, diff_log
