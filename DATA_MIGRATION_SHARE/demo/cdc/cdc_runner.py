"""
Strict Update-Only CDC Runner (./demo/cdc/cdc_runner.py).

Rules enforced:
1. NEVER INSERT new records during CDC update (missing Zoho target -> SKIP & log).
2. UPDATE ONLY changed fields via PUT /crm/v7/Accounts/{id} with trigger=[].
3. Supports:
   - Dry-run console diff inspection (--dry)
   - Single-record update test (--customer-id 909082 or 167)
   - Remaining 9 benchmark records batch (--remaining-9) or all 10 (--all-10)
   - Watermark window scan (--since-days 15)
   - Delete / inactive / missing-ID detection + full API & timing telemetry
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

CDC_DIR = Path(__file__).resolve().parent
ROOT_DIR = CDC_DIR.parents[1]
POC_DIR = ROOT_DIR / "demo" / "poc"
MIGRATION_DIR = ROOT_DIR / "migration"
for p in (str(CDC_DIR), str(POC_DIR), str(MIGRATION_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from client import InstrumentedNetSuite, InstrumentedZohoCRM, RunTelemetry, check_environment_safety  # noqa: E402
from differ import NS_CDC_COLUMNS, compute_field_diff  # noqa: E402

REPORTS_DIR = CDC_DIR / "reports"

# 10 Benchmark NetSuite Customer IDs (167 = Mariann Sisco + 9 remaining)
BENCHMARK_10_IDS = [167, 198, 200, 213, 230, 6582, 6706, 7250, 90318, 274489]
REMAINING_9_IDS = [198, 200, 213, 230, 6582, 6706, 7250, 90318, 274489]


def _find_existing_zoho_account(crm: InstrumentedZohoCRM, ns_rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Search Zoho CRM Accounts ONLY (never inserts).
    Tries Net_Suite_ID (internal ID), then Net_Suite_ID (entityid), then Internal_ID, then Email.
    """
    ns_id = str(ns_rec.get("id") or "").strip()
    eid = str(ns_rec.get("entityid") or "").strip()
    email = str(ns_rec.get("email") or "").strip()

    for criteria in (
        f"(Net_Suite_ID:equals:{ns_id})" if ns_id else "",
        f"(Net_Suite_ID:equals:{eid})" if eid and eid != ns_id else "",
        f"(Internal_ID:equals:{ns_id})" if ns_id else "",
        f"(Email:equals:{email})" if email else "",
    ):
        if not criteria:
            continue
        rows = crm.search_records("Accounts", criteria)
        if rows:
            return rows[0]
    return None


def run_cdc(
    customer_ids: Optional[List[int]] = None,
    since_days: Optional[int] = None,
    dry_run: bool = True,
    target_env: str = "sandbox",
) -> Dict[str, Any]:
    check_environment_safety(target_env, dry_run)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    telemetry = RunTelemetry()
    ns = InstrumentedNetSuite(telemetry)
    crm = InstrumentedZohoCRM(telemetry)

    try:
        cols_sql = ", ".join(NS_CDC_COLUMNS)
        if customer_ids:
            ids_csv = ", ".join(str(int(i)) for i in customer_ids)
            sql = f"SELECT {cols_sql} FROM customer WHERE id IN ({ids_csv})"
            ns_rows = ns.query(sql)
        else:
            days = since_days if since_days is not None else 15
            wm = (dt.datetime.now() - dt.timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
            sql = f"SELECT {cols_sql} FROM customer WHERE lastmodifieddate > {{ts '{wm}'}} AND ROWNUM <= 25"
            ns_rows = ns.query(sql)

        found_ids = {int(r["id"]) for r in ns_rows}
        missing_ids = [i for i in (customer_ids or []) if i not in found_ids]

        acct_fields = set(crm.get_module_fields("Accounts").keys())

        print("=" * 96)
        print(f"STRICT UPDATE-ONLY CDC | Mode: {'DRY-RUN' if dry_run else 'LIVE PUT'} | NetSuite Rows: {len(ns_rows)}")
        print("=" * 96)
        print(f"{'NS ID':<8} | {'Entity':<8} | {'Name':<24} | {'Zoho ID':<19} | {'Changed':<8} | {'Action'}")
        print("-" * 96)

        counts = {"evaluated": 0, "updated": 0, "would_update": 0, "in_sync": 0, "skipped_missing_zoho": 0, "inactive_or_deleted_ns": 0, "failed": 0}
        details: List[Dict[str, Any]] = []

        for mid in missing_ids:
            counts["inactive_or_deleted_ns"] += 1
            print(f"{mid:<8} | {'?':<8} | {'(Not in NetSuite)':<24} | {'-':<19} | {'0':<8} | EDGE: MISSING_IN_NS (Deleted/Merged)")
            details.append({"ns_id": mid, "action": "MISSING_IN_NETSUITE"})

        for rec in ns_rows:
            counts["evaluated"] += 1
            ns_id = int(rec["id"])
            eid = str(rec.get("entityid") or "")
            name = str(rec.get("entitytitle") or rec.get("altname") or "")[:24]

            if str(rec.get("isinactive") or "F").upper() == "T":
                counts["inactive_or_deleted_ns"] += 1

            z_acc = _find_existing_zoho_account(crm, rec)
            if not z_acc:
                counts["skipped_missing_zoho"] += 1
                print(f"{ns_id:<8} | {eid:<8} | {name:<24} | {'NOT FOUND':<19} | {'0':<8} | SKIPPED (No insert allowed)")
                details.append({"ns_id": ns_id, "entity_id": eid, "action": "SKIPPED_NOT_IN_ZOHO"})
                continue

            z_id = str(z_acc["id"])
            patch, diffs = compute_field_diff(rec, z_acc, allowed_zoho_fields=acct_fields)

            if not diffs:
                counts["in_sync"] += 1
                print(f"{ns_id:<8} | {eid:<8} | {name:<24} | {z_id:<19} | {'0':<8} | IN SYNC")
                details.append({"ns_id": ns_id, "entity_id": eid, "zoho_id": z_id, "action": "IN_SYNC", "diffs": []})
                continue

            if dry_run:
                counts["would_update"] += 1
                diff_names = ", ".join(d["field"] for d in diffs[:4])
                print(f"{ns_id:<8} | {eid:<8} | {name:<24} | {z_id:<19} | {len(diffs):<8} | DRY-RUN WOULD PATCH: {diff_names}")
                details.append({"ns_id": ns_id, "entity_id": eid, "zoho_id": z_id, "action": "DRY_RUN_WOULD_UPDATE", "diffs": diffs, "patch": patch})
            else:
                patch_with_id = {"id": z_id, **patch}
                resp = crm.auth.request(
                    "PUT",
                    f"{crm.base}/Accounts",
                    json_body={"data": [patch_with_id], "trigger": []},
                )
                item = resp.json().get("data", [{}])[0] if resp.status_code in (200, 201) else {}
                if resp.status_code in (200, 201) and (item.get("status") == "success" or item.get("code") == "SUCCESS"):
                    counts["updated"] += 1
                    diff_names = ", ".join(d["field"] for d in diffs[:4])
                    print(f"{ns_id:<8} | {eid:<8} | {name:<24} | {z_id:<19} | {len(diffs):<8} | UPDATED ONLY: {diff_names}")
                    details.append({"ns_id": ns_id, "entity_id": eid, "zoho_id": z_id, "action": "UPDATED", "diffs": diffs, "patch": patch})
                else:
                    counts["failed"] += 1
                    print(f"{ns_id:<8} | {eid:<8} | {name:<24} | {z_id:<19} | {len(diffs):<8} | FAILED: {resp.text[:80]}")
                    details.append({"ns_id": ns_id, "entity_id": eid, "zoho_id": z_id, "action": "FAILED", "error": resp.text[:400]})

        print("=" * 96)
        report = {
            "mode": "dry_run" if dry_run else "live",
            "target_env": target_env,
            "counts": counts,
            "telemetry": telemetry.summary(records_processed=max(counts["evaluated"], 1)),
            "details": details,
        }
        out_path = REPORTS_DIR / f"cdc_{'dry' if dry_run else 'live'}_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        print(f"[OK] CDC report saved: {out_path}")
        print(f"[TELEMETRY] {json.dumps(report['telemetry'])}")
        return report
    finally:
        ns.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Strict Update-Only NetSuite -> Zoho CDC Runner")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--customer-id", type=int, help="Single customer CDC test (e.g. 909082 or 167)")
    group.add_argument("--customer-ids", type=str, help="Comma-separated NetSuite IDs")
    group.add_argument("--remaining-9", action="store_true", help="Run CDC on the remaining 9 benchmark customers")
    group.add_argument("--all-10", action="store_true", help="Run CDC on all 10 benchmark customers")
    group.add_argument("--since-days", type=int, help="Scan NetSuite customers modified in last N days")
    parser.add_argument("--dry", action="store_true", help="Dry-run only (no Zoho PUT writes)")
    parser.add_argument("--env", choices=["sandbox", "prod"], default="sandbox")
    args = parser.parse_args()

    ids: Optional[List[int]] = None
    if args.customer_id:
        ids = [args.customer_id]
    elif args.customer_ids:
        ids = [int(x.strip()) for x in args.customer_ids.split(",") if x.strip()]
    elif args.remaining_9:
        ids = REMAINING_9_IDS
    elif args.all_10:
        ids = BENCHMARK_10_IDS

    run_cdc(customer_ids=ids, since_days=args.since_days, dry_run=args.dry, target_env=args.env)


if __name__ == "__main__":
    main()
