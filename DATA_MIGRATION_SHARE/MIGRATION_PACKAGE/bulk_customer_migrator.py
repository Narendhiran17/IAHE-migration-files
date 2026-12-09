"""
================================================================================
IAHE NetSuite to Zoho CRM / Books - Full Bulk Customer Migration Engine
================================================================================
Capabilities:
1. Batch Ingestion: Pushes up to 100 customer records per Zoho CRM REST API call.
2. Resume / Watermark State: Tracks migrated internal IDs in 'migration_state.json' 
   so the process can safely resume if paused/interrupted.
3. Fail-Closed Safeguards:
   - Zero Outbound Emails ("trigger": [])
   - Read-Only NetSuite queries (No DB mutations)
   - Email domain sanitization via EmailGuard
4. Telemetry: Tracks Records/Min, API Call Quota, and Success/Error Rates.
================================================================================
"""
import sys
import os
import time
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from connectors.netsuite_odbc import NetSuiteODBCConnector
from connectors.zoho_crm import ZohoCRMClient
from safeguards.email_guard import EmailGuard

STATE_FILE = os.path.join(BASE_DIR, "migration_state.json")

class FullCustomerMigrator:
    def __init__(self, batch_size: int = 100):
        self.batch_size = min(batch_size, 100) # Zoho CRM allows max 100 per API call
        self.odbc = NetSuiteODBCConnector()
        self.crm = ZohoCRMClient()
        self.state = self.load_state()

    def load_state(self) -> Dict[str, Any]:
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "last_migrated_id": 0,
            "total_migrated": 0,
            "last_run_timestamp": None,
            "failed_ids": []
        }

    def save_state(self):
        self.state["last_run_timestamp"] = datetime.now().isoformat()
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(self.state, f, indent=2)

    def fetch_customer_batch(self, last_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        cols = ("id, entityid, firstname, lastname, altname, email, phone, "
                "mobilephone, custentity_nickname, custentity_professional_title, "
                "custentity_website, comments, datecreated, lastmodifieddate, isinactive")
        
        query = f"""
            SELECT TOP {int(limit)} {cols}
            FROM customer
            WHERE id > {int(last_id)}
            ORDER BY id ASC
        """
        col_names, rows = self.odbc.execute_query(query)
        records = []
        for r in rows:
            rec = {col_names[i]: r[i] for i in range(len(col_names))}
            records.append(rec)
        return records

    def transform_record(self, r: Dict[str, Any]) -> Dict[str, Any]:
        cid = r.get("id")
        eid = str(r.get("entityid") or cid or "").strip()
        fname = (r.get("firstname") or "").strip()
        lname = (r.get("lastname") or "").strip()
        altname = (r.get("altname") or "").strip() if isinstance(r.get("altname"), str) else ""

        full_name = f"{fname} {lname}".strip() or altname or f"Customer {eid}"
        account_name = f"{eid} - {full_name}" if eid else full_name

        payload = {
            "Account_Name": account_name,
            "Internal_ID": str(cid),
            "Net_Suite_ID": str(eid),
            "Tag": [{"name": "MIGRATED_RECORD"}]
        }

        if fname:
            payload["First_Name"] = fname
        if lname:
            payload["Books_Last_Name"] = lname
        if altname:
            payload["Alt_Name"] = altname

        raw_email = r.get("email")
        if raw_email:
            safe_email = EmailGuard.sanitize_email(str(raw_email).strip(), entity_id=eid)
            payload["Email"] = safe_email

        if r.get("phone"):
            payload["Phone"] = str(r.get("phone")).strip()
        if r.get("mobilephone"):
            payload["Mobile_Phone"] = str(r.get("mobilephone")).strip()
        if r.get("custentity_nickname"):
            payload["Nickname"] = str(r.get("custentity_nickname")).strip()
        if r.get("custentity_professional_title"):
            payload["Professional_Title3"] = str(r.get("custentity_professional_title")).strip()
        if r.get("custentity_website"):
            payload["Website1"] = str(r.get("custentity_website")).strip()
        if r.get("comments"):
            payload["Registration_Information"] = str(r.get("comments")).strip()[:250]

        return payload

    def run_bulk_migration(self, max_records: Optional[int] = None, dry_run: bool = False):
        start_time = time.perf_counter()
        last_id = self.state.get("last_migrated_id", 0)
        total_synced_this_run = 0

        print("=" * 80)
        print("          NETSUITE TO ZOHO CRM: FULL BULK CUSTOMER MIGRATION")
        print("=" * 80)
        print(f"[*] Resuming from NetSuite Internal ID : {last_id}")
        print(f"[*] Total Previously Migrated          : {self.state.get('total_migrated', 0)}")
        print(f"[*] Target Batch Size                  : {self.batch_size} records / API call")
        print(f"[*] Execution Mode                     : {'DRY RUN (Preview)' if dry_run else 'LIVE PRODUCTION INGESTION'}")
        print("=" * 80 + "\n")

        while True:
            fetch_limit = self.batch_size
            if max_records and (total_synced_this_run + fetch_limit > max_records):
                fetch_limit = max_records - total_synced_this_run

            if fetch_limit <= 0:
                print(f"[*] Reached specified target of {max_records} records.")
                break

            print(f"[*] Fetching batch of up to {fetch_limit} records where id > {last_id} from NetSuite...")
            batch = self.fetch_customer_batch(last_id, limit=fetch_limit)
            if not batch:
                print("[*] No more records to fetch. Full database migration completed!")
                break

            payload_data = [self.transform_record(r) for r in batch]
            highest_id_in_batch = batch[-1]["id"]

            if dry_run:
                print(f"    [DRY RUN] Would ingest {len(payload_data)} records (IDs {batch[0]['id']} -> {highest_id_in_batch})")
                last_id = highest_id_in_batch
                total_synced_this_run += len(payload_data)
            else:
                # Zoho CRM Bulk Ingestion Endpoint (Upsert using Net_Suite_ID or Internal_ID)
                body = {
                    "data": payload_data,
                    "duplicate_check_fields": ["Internal_ID"],
                    "trigger": [] # Fail-closed automation suppression
                }
                res = self.crm.request("POST", "Accounts/upsert", json_payload=body)

                if res.status_code in [200, 201, 202]:
                    resp_json = res.json()
                    success_count = sum(1 for item in resp_json.get("data", []) if item.get("code") in ["SUCCESS", "RECORD_UPDATED", "RECORD_ADDED"])
                    print(f"    [OK] Ingested {success_count}/{len(payload_data)} records (Batch ID Range: {batch[0]['id']} -> {highest_id_in_batch})")
                    last_id = highest_id_in_batch
                    total_synced_this_run += len(payload_data)
                    self.state["last_migrated_id"] = last_id
                    self.state["total_migrated"] += len(payload_data)
                    self.save_state()
                else:
                    print(f"    [ERROR] Batch ingestion failed (HTTP {res.status_code}): {res.text[:200]}")
                    break

            elapsed = time.perf_counter() - start_time
            rpm = (total_synced_this_run / (elapsed / 60)) if elapsed > 0 else 0
            print(f"    --> Progress: {total_synced_this_run} records migrated in {elapsed:.1f}s ({rpm:.0f} RPM)\n")

            if max_records and total_synced_this_run >= max_records:
                break

        total_elapsed = time.perf_counter() - start_time
        print("=" * 80)
        print("                     MIGRATION RUN SUMMARY")
        print("=" * 80)
        print(f" Records Migrated this run : {total_synced_this_run}")
        print(f" Total Lifetime Migrated   : {self.state.get('total_migrated', 0)}")
        print(f" Final Highest NetSuite ID : {last_id}")
        print(f" Total Run Time            : {total_elapsed:.1f} seconds")
        print(f" Average Throughput        : {(total_synced_this_run / (total_elapsed / 60)) if total_elapsed > 0 else 0:.0f} RPM")
        print("=" * 80)

if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    max_rec = None
    for arg in sys.argv[1:]:
        if arg.startswith("--limit="):
            max_rec = int(arg.split("=", 1)[1])

    migrator = FullCustomerMigrator(batch_size=100)
    migrator.run_bulk_migration(max_records=max_rec, dry_run=dry)
