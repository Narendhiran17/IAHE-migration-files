"""
Email Message Transformer.
Formats NetSuite messages for Zoho CRM /actions/associate_email audit endpoint.
"""
from typing import Dict, Any, List
from safeguards.email_guard import EmailGuard

def transform_message_to_associate_payload(msg: Dict[str, Any], entity_id: str) -> Dict[str, Any]:
    """
    Transforms a single NetSuite message record into an associate_email payload.
    """
    subject = msg.get("subject") or "(No Subject)"
    content = msg.get("htmlmessage") or msg.get("message") or ""
    sender = EmailGuard.sanitize_email(msg.get("authoremail") or "info@iahe.com", entity_id=entity_id)
    recipient_raw = msg.get("recipientemail") or f"customer_{entity_id}@iahe.test"
    recipient_safe = EmailGuard.sanitize_email(recipient_raw, entity_id=entity_id)
    date_time = str(msg.get("datetime") or msg.get("messagedate") or "2024-01-01T00:00:00Z")
    msg_id = f"NS_MSG_{msg.get('id') or entity_id}"

    return EmailGuard.build_associate_email_payload(
        subject=subject,
        content=content,
        sender=sender,
        to_recipients=[recipient_safe],
        date_time=date_time,
        original_message_id=msg_id,
        rich_text=bool(msg.get("htmlmessage"))
    )
