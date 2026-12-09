"""
Academic Workshop & Class Registration Transformers.
Maps NetSuite class items to Zoho CRM `Classes_Taken` and `Future_Class_Registration` modules.
Enforces universal naming conventions and foreign key lookups.
"""
from typing import Dict, Any, Optional
from config.constants import TAG_TEST

def build_classes_taken_payload(
    cls_item: Dict[str, Any],
    account_id: str,
    entity_id: str,
    class_code_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Builds payload for Zoho CRM `Classes_Taken` module.
    Naming: "{entityid} - {Class_Code} Completed"
    """
    code_str = cls_item.get("class_code") or "CLASS"
    comp_date = cls_item.get("end_date") or cls_item.get("start_date") or cls_item.get("tran_date") or "2024-01-18"
    reg_date = cls_item.get("start_date") or cls_item.get("tran_date") or "2024-01-15"
    cls_name = f"{entity_id} - {code_str} Completed"

    payload: Dict[str, Any] = {
        "Name": cls_name,
        "Customer": {"id": account_id},
        "Registration_Date": reg_date,
        "Completed_Date": comp_date,
        "Status": "Completed",
        "Net_Suite_ID": str(entity_id),
        "Tag": TAG_TEST
    }
    if class_code_id:
        payload["Class_Code"] = {"id": class_code_id}
    return payload


def build_future_class_payload(
    cls_item: Dict[str, Any],
    account_id: str,
    entity_id: str,
    class_code_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Builds payload for Zoho CRM `Future_Class_Registration` module.
    Naming: "{entityid} - {Class_Code} {Start_Date}"
    """
    code_str = cls_item.get("class_code") or "CLASS"
    start_date = cls_item.get("start_date") or "2027-01-01"
    fut_name = f"{entity_id} - {code_str} {start_date}"

    payload: Dict[str, Any] = {
        "Name": fut_name,
        "People": {"id": account_id},
        "Class_Start_Date": start_date,
        "Tag": TAG_TEST
    }
    if class_code_id:
        payload["Class_Code"] = {"id": class_code_id}
    return payload
