"""
Entry Point: Change Data Capture (CDC / Delta Sync) (R2).
Usage:
    python run_cdc.py --since "2026-11-10 00:00:00"
"""
import argparse
import sys
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from cdc.cdc_engine import CDCEngine

def main():
    parser = argparse.ArgumentParser(description="Run NetSuite Change Data Capture (CDC) Delta Sync")
    parser.add_argument("--since", type=str, default=None, help="Baseline timestamp/watermark (e.g. '2026-11-10 00:00:00')")
    parser.add_argument("--entity", type=str, default="Customer", help="Entity to track changes for (default: Customer)")
    parser.add_argument("--batch-size", type=int, default=10, help="Max delta records to fetch per batch (default: 10)")
    parser.add_argument("--dry-run", action="store_true", help="Print delta payload without pushing updates to CRM")
    args = parser.parse_args()

    engine = CDCEngine()
    result = engine.run_delta_sync(
        since_timestamp=args.since,
        entity_name=args.entity,
        batch_size=args.batch_size,
        dry_run=args.dry_run
    )

    print(f"\n[OK] CDC Run Finished: {result['rows_found']} delta records found, {result['rows_synced']} synced.")
    sys.exit(0)

if __name__ == "__main__":
    main()
