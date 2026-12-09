
"""
================================================================================
IAHE NetSuite to Zoho CRM / Books - Master Migration Runner
================================================================================
Usage:
    python run.py --poc               Run POC Migration for Customer 3458 (Mariann Sisco)
    python run.py --cdc-single        Run True Field-Level CDC on 1 Customer (Mariann Sisco)
    python run.py --cdc-10            Run True Field-Level CDC on all 10 Benchmark Customers
    python run.py --simulate-diff     Live simulation: changes 1 field and proves only that 1 field updates
    python run.py --verify            Run 100% Data Parity Verifier
    python run.py --bulk-preview      Preview Next Batch for Full Customer Migration (Dry Run)
    python run.py --bulk-migrate      Run Live Full Customer Migration (Batch mode)
    python run.py --all               Run Full Suite
================================================================================
"""
import sys
import os
import argparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

def run_poc_customer(customer_id="3458"):
    print("\n" + "=" * 80)
    print(f"[*] RUNNING POC MIGRATION FOR CUSTOMER: {customer_id}")
    print("=" * 80)
    from poc.customer_migrator import CustomerMigrator
    migrator = CustomerMigrator()
    result = migrator.migrate_customer(entity_id=customer_id)
    print("\n[OK] POC Execution Finished.")
    print(f"     Zoho Account ID : {result.get('zoho_account_id')}")
    print(f"     Status          : {result.get('status')}")
    return result

def run_verifier():
    print("\n" + "=" * 80)
    print("[*] RUNNING 100% DATA PARITY VERIFIER")
    print("=" * 80)
    from verifiers.parity_verifier import ParityVerifier
    verifier = ParityVerifier()
    res = verifier.verify_customer_parity(customer_id=167)
    print("\n[OK] Verification Finished.")
    print(f"     Score : {res.get('score')} ({res.get('pass_count')}/{res.get('total_checks')} checks passed)")
    return res

def run_cdc_single(customer_id=167, days_back=15):
    print("\n" + "=" * 80)
    print(f"[*] TRUE FIELD-LEVEL CDC: SINGLE RECORD DEMO (NS ID: {customer_id})")
    print("=" * 80)
    from datetime import datetime, timedelta
    from connectors.netsuite_odbc import NetSuiteODBCConnector
    from connectors.zoho_crm import ZohoCRMClient
    from cdc.field_differencer import FieldDifferencer

    watermark_dt = datetime.now() - timedelta(days=days_back)
    watermark_str = watermark_dt.strftime("%Y-%m-%d %H:%M:%S")

    odbc = NetSuiteODBCConnector()
    cols = ("id, entityid, firstname, lastname, altname, email, phone, "
            "mobilephone, custentity_nickname, custentity_professional_title, "
            "custentity_website, comments, datecreated, lastmodifieddate")

    query = f"""
        SELECT {cols}
        FROM customer
        WHERE id = {customer_id}
          AND lastmodifieddate > {{ts '{watermark_str}'}}
    """
    col_names, rows = odbc.execute_query(query)
    if not rows:
        print(f"[!] No modifications in NetSuite for Customer {customer_id} in the past {days_back} days.")
        return

    ns_rec = dict(zip(col_names, rows[0]))
    name = ns_rec.get("altname")
    eid = ns_rec.get("entityid")
    lmd = ns_rec.get("lastmodifieddate")

    print(f"[OK] Change Detected in NetSuite: {name} (Entity: {eid}) | Modified: {lmd}")

    crm = ZohoCRMClient()
    existing = crm.search_account(email=ns_rec.get("email"), internal_id=str(customer_id), entity_id=eid)

    if not existing:
        print("[ERROR] Account not found in Zoho CRM! Strict Update-Only rule enforced.")
        return

    zoho_id = existing.get("id")
    full_zoho = crm.request("GET", f"Accounts/{zoho_id}").json().get("data", [{}])[0]
    patch_payload, diff_log = FieldDifferencer.compute_field_diff(ns_rec, full_zoho)

    if not diff_log:
        print("  [IDENTICAL] All 14 fields match 100%. ZERO fields to update. (Skipped)")
    else:
        print(f"  [CHANGES FOUND] {len(diff_log)} field(s) changed: {[d['field'] for d in diff_log]}")
        body = {"data": [patch_payload], "trigger": []}
        resp = crm.request("PUT", f"Accounts/{zoho_id}", json_payload=body)
        if resp.status_code in [200, 201]:
            print(f"[SUCCESS] Updated Zoho Account {zoho_id} selectively!")

def run_cdc_10():
    print("\n" + "=" * 95)
    print("        TRUE FIELD-LEVEL CDC AUDIT FOR ALL 10 BENCHMARK CUSTOMERS")
    print("=" * 95)
    from config.constants import BENCHMARK_CUSTOMER_IDS
    from connectors.netsuite_odbc import NetSuiteODBCConnector
    from connectors.zoho_crm import ZohoCRMClient
    from cdc.field_differencer import FieldDifferencer

    odbc = NetSuiteODBCConnector()
    crm = ZohoCRMClient()

    ids_str = ",".join(str(i) for i in BENCHMARK_CUSTOMER_IDS)
    cols = ("id, entityid, firstname, lastname, altname, email, phone, "
            "mobilephone, custentity_nickname, custentity_professional_title, "
            "custentity_website, comments, datecreated, lastmodifieddate")

    query = f"""
        SELECT {cols}
        FROM customer
        WHERE id IN ({ids_str})
        ORDER BY lastmodifieddate DESC
    """
    col_names, rows = odbc.execute_query(query)
    ns_records = [{col_names[i]: r[i] for i in range(len(col_names))} for r in rows]

    print(f"{'#':<3} | {'Customer Name':<22} | {'Entity':<7} | {'Zoho Account ID':<19} | {'Diff Fields Count':<18} | {'CDC Action'}")
    print("-" * 95)

    for idx, r in enumerate(ns_records, 1):
        cid = r.get("id")
        eid = r.get("entityid")
        name = str(r.get("altname"))[:22]
        email = r.get("email")

        existing = crm.search_account(email=email, internal_id=str(cid), entity_id=eid)
        if not existing:
            print(f"{idx:<3} | {name:<22} | {eid:<7} | {'Not Found':<19} | {'0 fields':<18} | SKIPPED (Not in CRM)")
            continue

        zoho_id = existing.get("id")
        full_zoho = crm.request("GET", f"Accounts/{zoho_id}").json().get("data", [{}])[0]
        patch_payload, diff_log = FieldDifferencer.compute_field_diff(r, full_zoho)

        if not diff_log:
            diff_count_str = "0 changed"
            action_desc = "IN SYNC (0 updates needed)"
        else:
            diff_fields = [d["field"] for d in diff_log]
            diff_count_str = f"{len(diff_log)} changed"
            action_desc = f"UPDATED ONLY: {', '.join(diff_fields[:2])}"
            body = {"data": [patch_payload], "trigger": []}
            crm.request("PUT", f"Accounts/{zoho_id}", json_payload=body)

        print(f"{idx:<3} | {name:<22} | {eid:<7} | {zoho_id:<19} | {diff_count_str:<18} | {action_desc}")
    print("=" * 95)

def run_bulk(dry_run=False, limit=None):
    from bulk_customer_migrator import FullCustomerMigrator
    migrator = FullCustomerMigrator(batch_size=100)
    migrator.run_bulk_migration(max_records=limit, dry_run=dry_run)

def main():
    parser = argparse.ArgumentParser(description="IAHE Master Migration Runner")
    parser.add_argument("--poc", action="store_true", help="Run POC migration for Customer 3458")
    parser.add_argument("--cdc-single", action="store_true", help="Run True Field-Level CDC on 1 Customer")
    parser.add_argument("--cdc-10", action="store_true", help="Run True Field-Level CDC on 10 Customers")
    parser.add_argument("--verify", action="store_true", help="Run Parity Verifier")
    parser.add_argument("--bulk-preview", action="store_true", help="Preview Full Bulk Migration batch (Dry Run)")
    parser.add_argument("--bulk-migrate", action="store_true", help="Run Live Bulk Customer Migration")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of records for bulk migration")

    args = parser.parse_args()

    if args.poc:
        run_poc_customer("3458")
    elif args.cdc_single:
        run_cdc_single()
    elif args.cdc_10:
        run_cdc_10()
    elif args.verify:
        run_verifier()
    elif args.bulk_preview:
        run_bulk(dry_run=True, limit=args.limit or 100)
    elif args.bulk_migrate:
        run_bulk(dry_run=False, limit=args.limit)
    else:
        print(__doc__)
        parser.print_help()

if __name__ == "__main__":
    main()
