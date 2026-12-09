"""
CDC Test Script for the 10 Benchmark Customer Records.
Tests change detection and incremental sync exclusively on the 10 benchmark customers.
"""
import sys, os
import json
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config.constants import BENCHMARK_CUSTOMER_IDS
from connectors.netsuite_odbc import NetSuiteODBCConnector
from cdc.delta_applier import DeltaApplier

def run_benchmark_cdc(watermark_ts="2026-11-10 00:00:00", dry_run=False):
    print("=" * 80)
    print("        CDC (CHANGE DATA CAPTURE) TEST FOR 10 BENCHMARK CUSTOMERS")
    print("=" * 80)
    print(f"[*] Benchmark IDs       : {BENCHMARK_CUSTOMER_IDS}")
    print(f"[*] Watermark Timestamp : {watermark_ts}")
    print(f"[*] Execution Mode      : {'DRY RUN (Preview Only)' if dry_run else 'LIVE INCREMENTAL SYNC'}")
    print("=" * 80)

    odbc = NetSuiteODBCConnector()
    ids_str = ",".join(str(i) for i in BENCHMARK_CUSTOMER_IDS)

    cols = ("id, entityid, firstname, lastname, altname, email, phone, "
            "mobilephone, custentity_nickname, custentity_professional_title, "
            "custentity_website, comments, datecreated, lastmodifieddate")

    query = f"""
        SELECT {cols}
        FROM customer
        WHERE id IN ({ids_str})
          AND lastmodifieddate > {{ts '{watermark_ts}'}}
        ORDER BY lastmodifieddate ASC, id ASC
    """

    print(f"\n[*] Step 1: Checking NetSuite for updates after {watermark_ts}...")
    col_names, rows = odbc.execute_query(query)
    delta_records = [{col_names[i]: r[i] for i in range(len(col_names))} for r in rows]

    print(f"[OK] Found {len(delta_records)} out of {len(BENCHMARK_CUSTOMER_IDS)} benchmark records modified after watermark!\n")

    if not delta_records:
        print("[*] No updates found since watermark.")
        return

    print("-" * 80)
    print(f"{'NS ID':<8} | {'Entity ID':<10} | {'Customer Name':<25} | {'Last Modified Date':<22}")
    print("-" * 80)
    for r in delta_records:
        cid = r.get("id")
        eid = r.get("entityid") or str(cid)
        fname = r.get("firstname") or ""
        lname = r.get("lastname") or ""
        name = f"{fname} {lname}".strip() or (r.get("altname") or "Unknown")
        lmd = r.get("lastmodifieddate")
        print(f"{cid:<8} | {eid:<10} | {name:<25} | {str(lmd):<22}")
    print("-" * 80)

    applier = DeltaApplier()
    sync_results = []

    print(f"\n[*] Step 2: Processing Delta & Synchronizing with Zoho CRM...")
    for idx, r in enumerate(delta_records, 1):
        cid = r.get("id")
        eid = r.get("entityid")
        name = r.get("altname")
        patch_payload = applier.build_selective_patch_payload(r)
        
        print(f"\n[{idx}/{len(delta_records)}] Processing: NS ID {cid} ({name})")
        print(f"    Fields to update ({len(patch_payload)} fields): {list(patch_payload.keys())}")

        if dry_run:
            sync_results.append({
                "entity_id": eid,
                "internal_id": str(cid),
                "name": name,
                "action": "DRY_RUN_PREVIEW",
                "fields_patched": list(patch_payload.keys())
            })
        else:
            res = applier.apply_customer_delta(r)
            res["name"] = name
            sync_results.append(res)
            action = res.get("action", "FAILED")
            zid = res.get("zoho_id", "N/A")
            print(f"    --> Result: {action} (Zoho ID: {zid})")

    print("\n" + "=" * 80)
    print("                     CDC EXECUTION SUMMARY REPORT")
    print("=" * 80)
    print(f"Total Benchmark Records Checked : {len(BENCHMARK_CUSTOMER_IDS)}")
    print(f"Modified Records Detected (Delta): {len(delta_records)}")
    updated_cnt = sum(1 for s in sync_results if s.get("action") == "UPDATED")
    created_cnt = sum(1 for s in sync_results if s.get("action") == "CREATED")
    failed_cnt = sum(1 for s in sync_results if s.get("status") == "error")
    print(f"Records Successfully Updated   : {updated_cnt}")
    print(f"New Records Created            : {created_cnt}")
    print(f"Failed Records                 : {failed_cnt}")
    print("=" * 80)

if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    ts = "2026-11-10 00:00:00"
    for arg in sys.argv[1:]:
        if arg.startswith("--since="):
            ts = arg.split("=", 1)[1]
    run_benchmark_cdc(watermark_ts=ts, dry_run=dry)

