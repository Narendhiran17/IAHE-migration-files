"""
Generalized, Parameterized POC Migrator (./demo/poc/poc_migrator.py).
Works for ANY NetSuite customer ID(s) with zero hardcoded customer constants.

Usage:
    python poc_migrator.py --customer-id 909082 --dry
    python poc_migrator.py --customer-ids 909082,167 --dry
    python poc_migrator.py --customer-id 909082 --finance both --env prod
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List

POC_DIR = Path(__file__).resolve().parent
ROOT_DIR = POC_DIR.parents[1]
MIGRATION_DIR = ROOT_DIR / "migration"
for p in (str(POC_DIR), str(MIGRATION_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from client import RunTelemetry, check_environment_safety  # noqa: E402
from migrate_customer import run_migration  # noqa: E402

REPORTS_DIR = POC_DIR / "reports"


def run_poc(
    customer_ids: List[int],
    dry_run: bool = True,
    finance_mode: str = "both",
    target_env: str = "sandbox",
) -> Dict[str, Any]:
    """Run parameterized POC migration across one or more NetSuite customer IDs."""
    check_environment_safety(target_env, dry_run)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    telemetry = RunTelemetry()

    results: List[Dict[str, Any]] = []
    for cid in customer_ids:
        print("=" * 78)
        print(f"[POC] NetSuite Customer ID: {cid} | Mode: {'DRY-RUN' if dry_run else 'LIVE'} | Finance: {finance_mode}")
        print("=" * 78)
        res = run_migration(cid, dry_run=dry_run, finance_mode=finance_mode)
        steps_summary = {
            k: (
                {"to_upsert": v.get("to_upsert"), "already_in_crm": v.get("already_in_crm")}
                if k == "Products"
                else {
                    "count": v.get("count", len(v.get("created", [])) + len(v.get("updated", []))),
                    "created": len(v.get("created", [])),
                    "updated": len(v.get("updated", [])),
                    "errors": len(v.get("errors", [])),
                }
                if isinstance(v, dict)
                else v
            )
            for k, v in res.get("steps", {}).items()
        }
        results.append(
            {
                "customer_id": cid,
                "warnings": res.get("warnings", []),
                "skipped_count": len(res.get("skipped", [])),
                "steps": steps_summary,
            }
        )
        print(json.dumps(steps_summary, indent=2))

    report = {
        "mode": "dry_run" if dry_run else "live",
        "finance_mode": finance_mode,
        "target_env": target_env,
        "telemetry": telemetry.summary(records_processed=len(customer_ids)),
        "customers": results,
    }
    out_file = REPORTS_DIR / f"poc_{'dry' if dry_run else 'live'}_{'_'.join(str(c) for c in customer_ids)}.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n[OK] POC report saved: {out_file}")
    return report


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser(description="Generalized NetSuite -> Zoho POC Migrator")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--customer-id", type=int, help="Single NetSuite internal customer ID")
    group.add_argument("--customer-ids", type=str, help="Comma-separated NetSuite internal customer IDs")
    parser.add_argument("--dry", action="store_true", help="Dry run (no Zoho writes)")
    parser.add_argument("--finance", choices=["crm", "books", "both"], default="both")
    parser.add_argument("--env", choices=["sandbox", "prod"], default="sandbox")
    args = parser.parse_args()

    ids = [args.customer_id] if args.customer_id else [int(x.strip()) for x in args.customer_ids.split(",") if x.strip()]
    run_poc(ids, dry_run=args.dry, finance_mode=args.finance, target_env=args.env)


if __name__ == "__main__":
    main()
