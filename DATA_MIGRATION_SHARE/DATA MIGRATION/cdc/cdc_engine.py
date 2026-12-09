"""
Change Data Capture (CDC) Delta Sync Engine (R2).
Queries NetSuite for modified records since watermark, logs delta payload to console,
and synchronizes updates incrementally to Zoho CRM without overwriting unaffected fields.
"""
import json
import time
from typing import Dict, List, Any, Optional

from .watermark_store import WatermarkStore
from .delta_extractor import DeltaExtractor
from .delta_applier import DeltaApplier
from connectors.netsuite_odbc import NetSuiteODBCConnector
from connectors.zoho_crm import ZohoCRMClient
from benchmarking.telemetry import get_telemetry

class CDCEngine:
    """
    High-level Change Data Capture synchronizer.
    """
    def __init__(self, watermark_store: Optional[WatermarkStore] = None,
                 delta_extractor: Optional[DeltaExtractor] = None,
                 delta_applier: Optional[DeltaApplier] = None):
        self.store = watermark_store or WatermarkStore()
        self.extractor = delta_extractor or DeltaExtractor()
        self.applier = delta_applier or DeltaApplier()
        self.telemetry = get_telemetry()

    def get_watermark(self, entity_name: str = "Customer") -> str:
        return self.store.get_watermark(entity_name)

    def set_watermark(self, entity_name: str, watermark: str, rows_synced: int = 0):
        self.store.set_watermark(entity_name, watermark, rows_synced)

    def run_delta_sync(self, since_timestamp: Optional[str] = None,
                       entity_name: str = "Customer",
                       batch_size: int = 10,
                       dry_run: bool = False) -> Dict[str, Any]:
        """
        Executes an end-to-end CDC cycle:
        1. Query NetSuite for records where lastmodifieddate > watermark.
        2. Output delta payload to console logs.
        3. Incrementally sync changed records to Zoho CRM.
        4. Advance persistent watermark.
        """
        start_time = time.perf_counter()
        baseline_wm = since_timestamp or self.get_watermark(entity_name)

        print("=" * 78, flush=True)
        print(f"   NETSUITE CDC DELTA SYNC: {entity_name.upper()}", flush=True)
        print("=" * 78, flush=True)
        print(f"[*] Baseline Watermark  : {baseline_wm}", flush=True)
        print(f"[*] Batch Size Limit    : {batch_size}", flush=True)
        print(f"[*] Execution Mode      : {'DRY RUN (No CRM updates)' if dry_run else 'LIVE INCREMENTAL SYNC'}", flush=True)

        print(f"\n[*] Querying NetSuite for records modified since {baseline_wm}...", flush=True)
        delta_rows = self.extractor.extract_delta(
            table=entity_name.lower(),
            watermark=baseline_wm,
            limit=batch_size
        )

        row_count = len(delta_rows)
        print(f"[OK] NetSuite returned {row_count} modified record(s).\n", flush=True)

        if not delta_rows:
            print("[*] No modified records found since watermark. CDC is up to date.", flush=True)
            elapsed = time.perf_counter() - start_time
            return {
                "watermark_used": baseline_wm,
                "rows_found": 0,
                "rows_synced": 0,
                "elapsed_seconds": round(elapsed, 2),
                "delta_records": []
            }

        # Output delta payload to console logs
        print("=" * 78, flush=True)
        print("                      VERIFIED NETSUITE DELTA PAYLOAD", flush=True)
        print("=" * 78, flush=True)
        for i, r in enumerate(delta_rows, 1):
            cid = r.get("id")
            eid = r.get("entityid") or str(cid)
            fname = r.get("firstname") or ""
            lname = r.get("lastname") or ""
            name = f"{fname} {lname}".strip() or (r.get("altname") or "Unknown")
            email = r.get("email") or "None"
            lmd = r.get("lastmodifieddate")
            created = r.get("datecreated")
            print(f" [{i:02d}] NS ID: {cid:8} | Entity: {eid:8} | Name: {name:<22} | Mod: {lmd} | Created: {created}", flush=True)
        print("=" * 78 + "\n", flush=True)

        sync_results = []
        newest_watermark = baseline_wm

        if not dry_run:
            print("[*] Applying incremental updates to Zoho CRM (Selective PATCH semantics)...", flush=True)
            for r in delta_rows:
                res = self.applier.apply_customer_delta(r)
                sync_results.append(res)
                action = res.get("action", "UNKNOWN")
                eid = res.get("entity_id")
                zid = res.get("zoho_id", "N/A")
                fields_cnt = len(res.get("fields_patched", []))
                print(f"   [{action:8}] Entity #{eid} -> Zoho Account ID: {zid} (Patched {fields_cnt} field(s))", flush=True)

                # Track highest watermark seen
                row_lmd = str(r.get("lastmodifieddate") or "")
                if row_lmd and row_lmd > newest_watermark:
                    newest_watermark = row_lmd

            # Advance persistent watermark
            if newest_watermark > baseline_wm:
                print(f"\n[*] Advancing persistent watermark to: {newest_watermark}", flush=True)
                self.set_watermark(entity_name, newest_watermark, rows_synced=row_count)
            else:
                self.set_watermark(entity_name, baseline_wm, rows_synced=row_count)

        elapsed = time.perf_counter() - start_time
        print(f"\n[OK] CDC Delta Sync Completed in {elapsed:.2f}s ({row_count} records processed).", flush=True)

        return {
            "watermark_used": baseline_wm,
            "newest_watermark": newest_watermark,
            "rows_found": row_count,
            "rows_synced": len(sync_results),
            "elapsed_seconds": round(elapsed, 2),
            "sync_results": sync_results
        }
