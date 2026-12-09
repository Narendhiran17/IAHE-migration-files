"""
Single-customer NetSuite -> Zoho CRM (and optional Zoho Books / Finance) migration CLI.

Usage:
    python migrate_customer.py --customer-id 909082 --dry
    python migrate_customer.py --customer-id 909082 --finance crm
    python migrate_customer.py --customer-id 909082 --finance both
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

# Ensure migration/ directory is on sys.path whether invoked from root or migration/
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import LOGS_DIR, REPORTS_DIR
from mapping import (
    derive_classes_and_registrations,
    transform_account,
    transform_invoice,
    transform_notes,
    transform_product,
    transform_sales_order,
    transform_triggered_emails,
)
from netsuite import NetSuiteExtractor
from zoho import ZohoBooksClient, ZohoCRMClient


def setup_logging(customer_id: int, dry_run: bool) -> Path:
    Path(LOGS_DIR).mkdir(parents=True, exist_ok=True)
    Path(REPORTS_DIR).mkdir(parents=True, exist_ok=True)
    mode = "dry" if dry_run else "live"
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = Path(LOGS_DIR) / f"migrate_{customer_id}_{mode}_{ts}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return log_path


def fetch_class_code_map(crm: ZohoCRMClient) -> Dict[str, str]:
    """Fetch Class_Codes Name -> Zoho ID and Internal_ID -> Zoho ID from Zoho CRM."""
    rows = crm.list_records("Class_Codes", fields="Name,Internal_ID", max_pages=10)
    out: Dict[str, str] = {}
    for r in rows:
        if r.get("Name"):
            out[str(r["Name"]).strip()] = str(r["id"])
        if r.get("Internal_ID"):
            out[f"ID:{str(r['Internal_ID']).strip()}"] = str(r["id"])
    return out


def fetch_existing_products_by_internal_id(crm: ZohoCRMClient, item_ids: List[int]) -> Dict[int, str]:
    """Check which NetSuite item IDs already exist in Zoho CRM Products via Search API."""
    found = crm._find_existing_by_field("Products", "Internal_ID", item_ids)
    return {int(k): v for k, v in found.items()}


def run_migration(customer_id: int, dry_run: bool, finance_mode: str) -> Dict[str, Any]:
    logger = logging.getLogger("migration.runner")
    ns = NetSuiteExtractor()
    crm = ZohoCRMClient()
    books = ZohoBooksClient(auth=crm.auth) if finance_mode in ("books", "both") else None

    summary: Dict[str, Any] = {
        "customer_id": customer_id,
        "dry_run": dry_run,
        "finance_mode": finance_mode,
        "warnings": [],
        "skipped": [],
        "steps": {},
        "dry_run_payloads": {},
    }

    try:
        logger.info("Extracting NetSuite customer %s...", customer_id)
        cust = ns.fetch_customer(customer_id)
        if not cust:
            raise RuntimeError(f"NetSuite customer {customer_id} not found.")
        entity_id = str(cust.get("entityid") or customer_id)

        addresses = ns.fetch_addresses(customer_id)
        contacts = ns.fetch_contacts(customer_id)
        licenses = ns.fetch_licenses(customer_id)
        notes = ns.fetch_notes(customer_id)
        txs, lines, items_by_id = ns.fetch_transactions_and_items(customer_id)
        messages = ns.fetch_messages(customer_id)
        subscriptions = ns.fetch_subscriptions(customer_id)
        course_avail = ns.fetch_map_ids("MAP_customer_custentity_course_available", customer_id)
        course_prosp = ns.fetch_map_ids("MAP_customer_custentity_course_prospect", customer_id)
        ta_ids = ns.fetch_map_ids("MAP_customer_custentity_teaching_assistant", customer_id)

        logger.info(
            "NetSuite counts: customer=1, addresses=%d, contacts=%d, licenses=%d, notes=%d, txs=%d, lines=%d, items=%d, messages=%d, subs=%d, ta=%s",
            len(addresses), len(contacts), len(licenses), len(notes),
            len(txs), len(lines), len(items_by_id), len(messages), len(subscriptions), ta_ids,
        )

        # Group lines by transaction ID
        lines_by_tx: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        for ln in lines:
            lines_by_tx[int(ln["transaction"])].append(ln)

        # ------------------------------------------------------------------
        # Level 0: Products & Class_Codes lookup
        # ------------------------------------------------------------------
        class_code_map = fetch_class_code_map(crm)
        ta_class_code_ids = [
            class_code_map[f"ID:{tid}"]
            for tid in ta_ids
            if f"ID:{tid}" in class_code_map
        ]

        all_item_ids = sorted(items_by_id.keys())
        existing_prod_map = fetch_existing_products_by_internal_id(crm, all_item_ids)
        product_payloads = [
            transform_product(items_by_id[iid], class_code_map)
            for iid in all_item_ids
            if iid not in existing_prod_map
        ]
        prod_res = crm.upsert_records(
            "Products",
            product_payloads,
            duplicate_check_fields=["Internal_ID"],
            dry_run=dry_run,
        )
        summary["steps"]["Products"] = {
            "total_ns_items": len(all_item_ids),
            "already_in_crm": len(existing_prod_map),
            "to_upsert": len(product_payloads),
            "result": prod_res,
        }
        summary["dry_run_payloads"]["Products"] = product_payloads

        # Build item_id -> CRM Product ID map (real in live mode, placeholder in dry-run)
        product_id_map: Dict[int, str] = dict(existing_prod_map)
        if not dry_run:
            for k, v in prod_res.get("id_map", {}).items():
                product_id_map[int(k)] = v
            if len(product_id_map) < len(all_item_ids):
                product_id_map.update(fetch_existing_products_by_internal_id(crm, all_item_ids))
        else:
            for iid in all_item_ids:
                product_id_map.setdefault(iid, f"DRYRUN_PROD_{iid}")

        # ------------------------------------------------------------------
        # Level 1: Accounts
        # ------------------------------------------------------------------
        acct_payload, acct_warnings = transform_account(
            cust, addresses, licenses, ta_class_code_ids,
            subscriptions, course_avail, course_prosp,
        )
        summary["warnings"].extend(acct_warnings)
        acct_res = crm.upsert_records(
            "Accounts",
            [acct_payload],
            duplicate_check_fields=["Net_Suite_ID"],
            dry_run=dry_run,
        )
        summary["steps"]["Accounts"] = acct_res
        summary["dry_run_payloads"]["Accounts"] = acct_payload
        account_id = (
            acct_res.get("id_map", {}).get(str(customer_id))
            or (acct_res["created"][0] if acct_res.get("created") else None)
            or (acct_res["updated"][0] if acct_res.get("updated") else None)
            or f"DRYRUN_ACCT_{customer_id}"
        )

        # ------------------------------------------------------------------
        # Level 2: Sales_Orders (CRM)
        # ------------------------------------------------------------------
        so_payloads: List[Dict[str, Any]] = []
        for tx in txs:
            if tx.get("type") == "SalesOrd":
                p = transform_sales_order(
                    tx, lines_by_tx[int(tx["id"])], account_id, entity_id, product_id_map, items_by_id
                )
                if p:
                    so_payloads.append(p)
                else:
                    summary["skipped"].append({"entity": "SalesOrd", "ns_id": tx["id"], "reason": "No mappable item lines"})

        so_res = crm.upsert_records(
            "Sales_Orders",
            so_payloads,
            duplicate_check_fields=["NetSuite_ID"],
            dry_run=dry_run,
        )
        summary["steps"]["Sales_Orders"] = so_res
        summary["dry_run_payloads"]["Sales_Orders"] = so_payloads
        so_id_map: Dict[str, str] = dict(so_res.get("id_map", {}))
        if dry_run:
            for p in so_payloads:
                so_id_map[str(p["NetSuite_ID"])] = f"DRYRUN_SO_{p['NetSuite_ID']}"

        # ------------------------------------------------------------------
        # Level 3: Invoices / Class Registrations (CRM)
        # ------------------------------------------------------------------
        inv_payloads: List[Dict[str, Any]] = []
        skipped_pymts = 0
        if finance_mode in ("crm", "both"):
            for tx in txs:
                tx_type = str(tx.get("type") or "")
                if tx_type == "SalesOrd":
                    continue
                if tx_type == "CustPymt":
                    skipped_pymts += 1
                    summary["skipped"].append({
                        "entity": "CustPymt",
                        "ns_id": tx["id"],
                        "reason": "Customer Payments have no separate Zoho CRM module (handled in Zoho Books when --finance books|both; CRM Invoices Payment_Status reflects paid state).",
                    })
                    continue
                p = transform_invoice(
                    tx, lines_by_tx[int(tx["id"])], account_id, entity_id,
                    product_id_map, items_by_id, so_id_map,
                )
                if p:
                    inv_payloads.append(p)
                else:
                    summary["skipped"].append({
                        "entity": tx_type,
                        "ns_id": tx["id"],
                        "reason": "No mappable item lines (e.g. header/payment-only line)",
                    })

            inv_res = crm.upsert_records(
                "Invoices",
                inv_payloads,
                duplicate_check_fields=["Books_Invoice_ID"],
                dry_run=dry_run,
            )
        else:
            inv_res = {"skipped_by_finance_mode": finance_mode}

        summary["steps"]["Invoices"] = inv_res
        summary["dry_run_payloads"]["Invoices"] = inv_payloads
        inv_id_map: Dict[str, str] = {}
        for k, v in inv_res.get("id_map", {}).items():
            inv_id_map[k.replace("NS-", "")] = v
        if dry_run:
            for p in inv_payloads:
                ns_tx = str(p["Books_Invoice_ID"]).replace("NS-", "")
                inv_id_map[ns_tx] = f"DRYRUN_INV_{ns_tx}"

        # ------------------------------------------------------------------
        # Level 4: Classes_Taken & Future_Class_Registration
        # ------------------------------------------------------------------
        classes_taken, future_regs = derive_classes_and_registrations(
            txs, lines_by_tx, items_by_id, class_code_map,
            product_id_map, inv_id_map, account_id, entity_id,
        )
        ct_res = crm.upsert_records(
            "Classes_Taken",
            classes_taken,
            duplicate_check_fields=["NetSuite_ID"],
            dry_run=dry_run,
        )
        fc_res = crm.upsert_records(
            "Future_Class_Registration",
            future_regs,
            duplicate_check_fields=["Name"],
            dry_run=dry_run,
        )
        summary["steps"]["Classes_Taken"] = ct_res
        summary["steps"]["Future_Class_Registration"] = fc_res
        summary["dry_run_payloads"]["Classes_Taken"] = classes_taken
        summary["dry_run_payloads"]["Future_Class_Registration"] = future_regs

        # ------------------------------------------------------------------
        # Level 5: Notes & Triggered_Emails
        # ------------------------------------------------------------------
        notes_payloads = transform_notes(notes)
        notes_res = crm.sync_account_notes(account_id, notes_payloads, dry_run=dry_run)
        summary["steps"]["Notes"] = notes_res
        summary["dry_run_payloads"]["Notes"] = notes_payloads

        te_payloads = transform_triggered_emails(messages, account_id, entity_id, inv_id_map)
        te_res = crm.upsert_records(
            "Triggered_Emails",
            te_payloads,
            duplicate_check_fields=["Name"],
            dry_run=dry_run,
        )
        summary["steps"]["Triggered_Emails"] = te_res
        summary["dry_run_payloads"]["Triggered_Emails"] = te_payloads

        # ------------------------------------------------------------------
        # Optional: Zoho Books (Zoho Finance) sync
        # ------------------------------------------------------------------
        if books is not None:
            zb_summary: Dict[str, Any] = {
                "status": "dry_run_planned" if dry_run else "synced",
                "customer_name": acct_payload["Account_Name"],
                "salesorders": 0,
                "invoices_and_cashsales": 0,
                "payments": 0,
                "creditnotes": 0,
                "errors": [],
            }
            if dry_run:
                zb_summary["salesorders"] = len([t for t in txs if t.get("type") == "SalesOrd"])
                zb_summary["invoices_and_cashsales"] = len([t for t in txs if t.get("type") in ("CustInvc", "CashSale")])
                zb_summary["payments"] = len([t for t in txs if t.get("type") == "CustPymt"])
                zb_summary["creditnotes"] = len([t for t in txs if t.get("type") == "CustCred"])
            else:
                try:
                    zc_id = books.find_or_create_customer(
                        acct_payload["Account_Name"],
                        acct_payload.get("Email", ""),
                        zcrm_account_id=account_id,
                        dry_run=False,
                    )
                    zb_summary["books_contact_id"] = zc_id
                    books_items = books.list_items_map()

                    def _books_line_items(tx_id: int) -> List[Dict[str, Any]]:
                        out_lines: List[Dict[str, Any]] = []
                        for ln in lines_by_tx.get(tx_id, []):
                            iraw = ln.get("item")
                            if not iraw or int(iraw) <= 0 or ln.get("iscogs") == "T":
                                continue
                            iid = int(iraw)
                            ns_it = items_by_id.get(iid, {})
                            sku = str(ns_it.get("itemid") or "").strip()
                            dname = str(ns_it.get("displayname") or sku or f"NS-Item-{iid}").strip()
                            qty = abs(float(ln.get("quantity") or 1)) or 1.0
                            rate = abs(float(ln.get("rate") or 0))
                            if rate == 0 and ln.get("foreignamount") is not None:
                                rate = round(abs(float(ln["foreignamount"])) / qty, 2)
                            row: Dict[str, Any] = {"name": dname[:100], "quantity": qty, "rate": rate}
                            if sku in books_items:
                                row["item_id"] = books_items[sku]
                            elif dname in books_items:
                                row["item_id"] = books_items[dname]
                            out_lines.append(row)
                        return out_lines

                    for tx in txs:
                        tx_type = str(tx.get("type") or "")
                        tx_id = int(tx["id"])
                        tdate = str(tx.get("trandate") or "")[:10]
                        ref = f"NS-{tx_id}"
                        try:
                            if tx_type == "SalesOrd":
                                li = _books_line_items(tx_id)
                                if li:
                                    books.create_salesorder({
                                        "customer_id": zc_id,
                                        "date": tdate,
                                        "reference_number": ref,
                                        "notes": str(tx.get("memo") or f"NetSuite SalesOrd #{tx.get('tranid')}"),
                                        "line_items": li,
                                    })
                                    zb_summary["salesorders"] += 1
                            elif tx_type in ("CustInvc", "CashSale"):
                                li = _books_line_items(tx_id)
                                if li:
                                    books.create_invoice({
                                        "customer_id": zc_id,
                                        "date": tdate,
                                        "reference_number": ref,
                                        "notes": str(tx.get("memo") or f"NetSuite {tx_type} #{tx.get('tranid')}"),
                                        "line_items": li,
                                    })
                                    zb_summary["invoices_and_cashsales"] += 1
                            elif tx_type == "CustPymt":
                                amt = abs(float(tx.get("foreigntotal") or 0))
                                if amt > 0:
                                    books.create_customer_payment({
                                        "customer_id": zc_id,
                                        "payment_mode": "Cash",
                                        "amount": amt,
                                        "date": tdate,
                                        "reference_number": ref,
                                        "description": f"NetSuite CustPymt #{tx.get('tranid')}",
                                    })
                                    zb_summary["payments"] += 1
                            elif tx_type == "CustCred":
                                li = _books_line_items(tx_id)
                                if li:
                                    books.create_creditnote({
                                        "customer_id": zc_id,
                                        "date": tdate,
                                        "reference_number": ref,
                                        "notes": str(tx.get("memo") or f"NetSuite CustCred #{tx.get('tranid')}"),
                                        "line_items": li,
                                    })
                                    zb_summary["creditnotes"] += 1
                        except Exception as zb_exc:
                            zb_summary["errors"].append({"tx_id": tx_id, "type": tx_type, "error": str(zb_exc)})
                except Exception as zb_top_exc:
                    zb_summary["status"] = "failed"
                    zb_summary["errors"].append({"error": str(zb_top_exc)})
            summary["steps"]["Zoho_Books"] = zb_summary

        # Check runtime CRM field gaps to report clearly to the user
        acct_fields = crm.get_module_fields("Accounts")
        inv_fields = crm.get_module_fields("Invoices")
        if "NS_Raw_JSON" not in acct_fields:
            summary["warnings"].append(
                "Zoho CRM Accounts does not yet have `NS_Raw_JSON` or `NS_Internal_ID` custom fields; they were stripped from live write payloads and archived in the local report."
            )
        if "NS_Internal_ID" not in inv_fields:
            summary["warnings"].append(
                "Zoho CRM Invoices does not yet have `NS_Internal_ID`; using `Books_Invoice_ID='NS-<id>'` for COQL dedupe."
            )

        report_name = f"{'dry_run' if dry_run else 'run'}_{customer_id}.json"
        report_path = Path(REPORTS_DIR) / report_name
        report_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
        logger.info("Saved %s", report_path)
        return summary
    finally:
        ns.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate one NetSuite customer to Zoho CRM/Books.")
    parser.add_argument("--customer-id", type=int, required=True, help="NetSuite internal customer ID (e.g. 909082)")
    parser.add_argument("--dry", action="store_true", help="Dry run only — zero writes to Zoho")
    parser.add_argument(
        "--finance",
        choices=["crm", "books", "both"],
        default="both",
        help="Target financial destination: crm (Invoices/Sales_Orders), books (Zoho Finance), or both",
    )
    args = parser.parse_args()
    setup_logging(args.customer_id, args.dry)
    run_migration(args.customer_id, dry_run=args.dry, finance_mode=args.finance)


if __name__ == "__main__":
    main()
