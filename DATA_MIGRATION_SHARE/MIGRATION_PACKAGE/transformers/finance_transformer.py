"""
Finance & Invoicing Transformers.
Maps NetSuite transactions to Zoho CRM `Invoices` (with mandatory `Product_Details` subform),
Zoho Books invoices, and Transaction Audit Notes. Also transforms PEI records.
"""
from typing import Dict, List, Any, Optional
from config.constants import TAG_TEST, ACTIVE_WORKSHOP_PRODUCT_ID

def build_crm_invoice_payload(
    t: Dict[str, Any],
    account_id: str,
    entity_id: str,
    active_prod_id: str = ACTIVE_WORKSHOP_PRODUCT_ID
) -> Dict[str, Any]:
    """
    Builds payload for Zoho CRM Invoices module with mandatory Product_Details subform.
    """
    tx_id = t["id"]
    tranid = t.get("tranid") or str(tx_id)
    amt = float(t.get("foreigntotal") or 0.0)
    is_paid = (t.get("status") == "B")
    books_inv_id = f"INV-{tranid}"
    inv_subject = f"{entity_id} - INV-{tranid} Class Registration"

    inv_date = str(t.get("trandate") or "2025-01-01")[:10]
    return {
        "Subject": inv_subject,
        "Account_Name": {"id": account_id},
        "Invoice_Date": inv_date,
        "Status": "Completed",
        "Payment_Status": "Paid" if is_paid else "Open",
        "Payment_Made": amt if is_paid else 0.0,
        "Balance_Due": 0.0 if is_paid else amt,
        "Books_Invoice_ID": books_inv_id,
        "Internal_ID": str(tx_id),
        "Net_Suite_ID": str(entity_id),
        "Memo": f"NetSuite Tx #{tx_id} ({t.get('type')}) - Status: {t.get('status')}",
        "Tag": TAG_TEST,
        "Product_Details": [
            {
                "product": {"id": active_prod_id},
                "quantity": 1,
                "list_price": amt if amt > 0 else 150.0,
                "total": amt if amt > 0 else 150.0
            }
        ]
    }


def build_books_invoice_payload(
    t: Dict[str, Any],
    customer_id: str
) -> Dict[str, Any]:
    """
    Builds payload for Zoho Books invoices endpoint.
    """
    tranid = t.get("tranid") or str(t["id"])
    amt = float(t.get("foreigntotal") or 0.0)
    inv_num = f"INV-{tranid}"

    return {
        "customer_id": customer_id,
        "invoice_number": inv_num,
        "date": t.get("trandate") or "2025-05-30",
        "due_date": t.get("trandate") or "2025-05-30",
        "line_items": [
            {
                "name": f"NetSuite Workshop #{tranid} ({t.get('type')})",
                "description": f"NetSuite Transaction #{tranid} (Internal ID: {t.get('id')})",
                "rate": amt,
                "quantity": 1
            }
        ],
        "notes": f"TEST_RECORD: Migrated from NetSuite Invoice #{tranid}"
    }


def build_transaction_audit_note_payload(
    account_id: str,
    entity_id: str,
    customer_id: Any,
    tx_list: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Builds transaction audit history note payload for Zoho CRM Notes module.
    """
    note_title = f"{entity_id} - NetSuite Invoices & Transaction History"
    lines = [
        "==================================================",
        f"  NETSUITE BENCHMARK CUSTOMER TRANSACTION HISTORY",
        f"  Customer NetSuite ID: {customer_id} | Entity ID: {entity_id}",
        "=================================================="
    ]
    # Group by type for clear audit breakdown
    type_counts = {}
    for t in tx_list:
        ttype = t.get("type") or "Unknown"
        type_counts[ttype] = type_counts.get(ttype, 0) + 1

    lines.append(f"TOTAL TRANSACTIONS IN NETSUITE: {len(tx_list)}")
    lines.append("SUMMARY BY TYPE:")
    for ttype, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        lines.append(f"  • {ttype}: {count}")
    lines.append("-" * 50)
    lines.append("RECENT TRANSACTIONS:")
    for t in tx_list[:150]:
        lines.append(f"• Tx #{t.get('id')} | TranID: {t.get('tranid')} | Date: {t.get('trandate')} | Type: {t.get('type')} | Total: ${t.get('foreigntotal')} | Status: {t.get('status')}")

    content = "\n".join(lines)
    if len(content) > 30000:
        content = content[:29900] + "\n...[Remaining transaction history preserved in NetSuite Archive]"

    return {
        "Parent_Id": account_id,
        "$se_module": "Accounts",
        "Note_Title": note_title,
        "Note_Content": content
    }


def build_pei_note_payload(
    p: Dict[str, Any],
    account_id: str,
    entity_id: str
) -> Dict[str, Any]:
    """
    Builds payload for Zoho CRM PEI_Notes module.
    """
    p_id = str(p.get("id"))
    p_name = p.get("name") or "Advisory"
    pei_display_name = f"{entity_id} - {p_name}"

    return {
        "Name": pei_display_name,
        "Student": {"id": account_id},
        "Message": str(p.get("message") or ""),
        "Is_Blocking": bool(p.get("is_blocking")),
        "NetSuite_ID": p_id,
        "Internal_ID": p_id,
        "Tag": TAG_TEST
    }
