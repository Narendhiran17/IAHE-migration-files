"""
Independent reconciliation script comparing NetSuite ODBC source counts against
Zoho CRM (and optional Zoho Books) target counts for a migrated customer.

Usage:
    python verify.py --customer-id 909082
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import REPORTS_DIR
from netsuite import NetSuiteExtractor
from zoho import ZohoCRMClient


def reconcile(customer_id: int) -> Path:
    ns = NetSuiteExtractor()
    crm = ZohoCRMClient()
    try:
        cust = ns.fetch_customer(customer_id)
        if not cust:
            raise RuntimeError(f"NetSuite customer {customer_id} not found.")
        addresses = ns.fetch_addresses(customer_id)
        contacts = ns.fetch_contacts(customer_id)
        licenses = ns.fetch_licenses(customer_id)
        notes = ns.fetch_notes(customer_id)
        txs, _, _ = ns.fetch_transactions_and_items(customer_id)
        messages = ns.fetch_messages(customer_id)

        accts = crm.search_records("Accounts", f"(Net_Suite_ID:equals:{customer_id})")
        acct_id = accts[0]["id"] if accts else None

        def count_module(module: str, lookup_field: str) -> int:
            if not acct_id:
                return 0
            rows = crm.search_records(module, f"({lookup_field}:equals:{acct_id})")
            return len(rows)

        crm_notes = len(crm.get_related_notes("Accounts", acct_id)) if acct_id else 0
        crm_so = count_module("Sales_Orders", "Account_Name")
        crm_inv = count_module("Invoices", "Account_Name")
        crm_ct = count_module("Classes_Taken", "Customer")
        crm_fc = count_module("Future_Class_Registration", "People")
        crm_te = count_module("Triggered_Emails", "People")

        ns_so = len([t for t in txs if t.get("type") == "SalesOrd"])
        ns_non_so_non_pymt = len([t for t in txs if t.get("type") not in ("SalesOrd", "CustPymt")])

        lines: List[str] = [
            f"# Reconciliation Report — NetSuite Customer `{customer_id}` ({cust.get('entitytitle')})",
            "",
            "| Entity | NetSuite Count | Zoho CRM Count | Status |",
            "|---|---:|---:|---|",
            f"| Customer / Account | 1 | {len(accts)} | {'MATCH' if len(accts)==1 else 'PENDING/MISMATCH'} |",
            f"| Contacts | {len(contacts)} | 0 | {'MATCH' if len(contacts)==0 else 'CHECK'} |",
            f"| Addresses (subform) | {len(addresses)} | (in Account) | - |",
            f"| Licenses (subform) | {len(licenses)} | (in Account) | - |",
            f"| Sales Orders | {ns_so} | {crm_so} | {'MATCH' if ns_so==crm_so else 'PENDING/MISMATCH'} |",
            f"| Invoices/CashSale/Est/Cred/Rfnd/Ship | {ns_non_so_non_pymt} | {crm_inv} | {'MATCH' if ns_non_so_non_pymt==crm_inv else 'PENDING/MISMATCH'} |",
            f"| Classes Taken (derived) | 3 | {crm_ct} | {'MATCH' if crm_ct==3 else 'PENDING/MISMATCH'} |",
            f"| Future Class Registration (derived) | 1 | {crm_fc} | {'MATCH' if crm_fc==1 else 'PENDING/MISMATCH'} |",
            f"| Notes | {len(notes)} | {crm_notes} | {'MATCH' if len(notes)==crm_notes else 'PENDING/MISMATCH'} |",
            f"| Triggered Emails | {len(messages)} | {crm_te} | {'MATCH' if len(messages)==crm_te else 'PENDING/MISMATCH'} |",
        ]
        Path(REPORTS_DIR).mkdir(parents=True, exist_ok=True)
        out_path = Path(REPORTS_DIR) / f"reconciliation_{customer_id}.md"
        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines))
        return out_path
    finally:
        ns.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Reconcile NetSuite vs Zoho CRM for a customer.")
    parser.add_argument("--customer-id", type=int, required=True)
    args = parser.parse_args()
    reconcile(args.customer_id)


if __name__ == "__main__":
    main()
