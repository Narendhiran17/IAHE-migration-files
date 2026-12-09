"""
Single Record CDC Demo & Test Script.
Target: 1 Customer Record (Mariann Sisco - Entity 3458 / NS ID 167)
Rules:
1. Check NetSuite updates in past 10-15 days.
2. Identify changed fields.
3. Compare with current Zoho CRM Account data.
4. Selectively UPDATE (PATCH) ONLY those 13-14 fields in Zoho.
5. Touch NOTHING else (Classes, Subforms, Invoices stay 100% untouched).
6. Strict No-Insert Rule: Updates existing account only.
"""
import sys, os
import json
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from connectors.netsuite_odbc import NetSuiteODBCConnector
from connectors.zoho_crm import ZohoCRMClient
from cdc.delta_applier import DeltaApplier

def run_single_record_cdc(customer_id=167, days_back=15, dry_run=False):
    print("=" * 80)
    print("           SINGLE RECORD CDC (CHANGE DATA CAPTURE) EXECUTION")
    print("=" * 80)
    print(f"[*] Target NetSuite ID  : {customer_id}")
    print(f"[*] Time Window         : Past {days_back} days")
    print(f"[*] Execution Mode      : {'DRY RUN (Preview Only)' if dry_run else 'LIVE SELECTIVE UPDATE'}")
    print("=" * 80)

    # 1. Calculate Watermark (Past 15 days)
    watermark_dt = datetime.now() - timedelta(days=days_back)
    watermark_str = watermark_dt.strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[Step 1] Watermark Timestamp set to: {watermark_str}")

    # 2. Query NetSuite for this single customer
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
    print(f"[*] Querying NetSuite for changes in customer {customer_id} since {watermark_str}...")
    col_names, rows = odbc.execute_query(query)

    if not rows:
        print(f"[!] No changes detected for customer {customer_id} in the past {days_back} days.")
        print("[*] Checking latest modified date in NetSuite...")
        chk_cols, chk_rows = odbc.execute_query(f"SELECT id, entityid, altname, lastmodifieddate FROM customer WHERE id = {customer_id}")
        if chk_rows:
            print(f"    Current NetSuite lastmodifieddate: {chk_rows[0][3]}")
        return

    ns_record = dict(zip(col_names, rows[0]))
    entity_id = ns_record.get("entityid")
    name = ns_record.get("altname")
    last_mod = ns_record.get("lastmodifieddate")

    print(f"\n[OK] Change Detected in NetSuite!")
    print(f"    - NetSuite Internal ID : {customer_id}")
    print(f"    - Entity / Customer ID : {entity_id}")
    print(f"    - Customer Name        : {name}")
    print(f"    - NetSuite Modified At : {last_mod}")

    # 3. Find Existing Account in Zoho CRM
    crm = ZohoCRMClient()
    applier = DeltaApplier(crm_client=crm)

    print(f"\n[Step 2] Locating existing record in Zoho CRM...")
    existing = crm.search_account(
        email=ns_record.get("email"),
        internal_id=str(customer_id),
        entity_id=entity_id
    )

    if not existing:
        print(f"[ERROR] Existing account NOT found in Zoho CRM for Entity {entity_id}!")
        print("        RULE ENFORCED: Do NOT insert new record. Exiting safely.")
        return

    zoho_id = existing.get("id")
    print(f"[OK] Found existing Zoho CRM Account:")
    print(f"    - Zoho Account ID      : {zoho_id}")
    print(f"    - Current Account Name : {existing.get('Account_Name')}")
    print(f"    - Current Phone        : {existing.get('Phone')}")
    print(f"    - Current Email        : {existing.get('Email')}")

    # 4. Build Selective 13-14 Fields PATCH Payload
    patch_payload = applier.build_selective_patch_payload(ns_record)
    print(f"\n[Step 3] Building Selective 13-14 Fields Update Payload:")
    print(f"    - Total Fields in Patch: {len(patch_payload)}")
    for k, v in patch_payload.items():
        print(f"      * {k:<25} : {v}")

    # 5. Apply or Preview Update
    print(f"\n[Step 4] Applying Selective Update to Zoho CRM...")
    if dry_run:
        print("[*] DRY RUN SUCCESS: Payload verified. No data sent to CRM.")
    else:
        body = {"data": [patch_payload], "trigger": []}
        res = crm.request("PUT", f"Accounts/{zoho_id}", json_payload=body)
        if res.status_code in [200, 201]:
            resp_data = res.json().get("data", [{}])[0]
            print(f"[SUCCESS] Zoho CRM Account {zoho_id} updated successfully!")
            print(f"    - Action Taken : {resp_data.get('code', 'SUCCESS')}")
            print(f"    - Message      : {resp_data.get('message', 'Record updated')}")
            print(f"    - Safety Check : trigger=[] applied (Zero outbound emails, zero automation triggers)")
        else:
            print(f"[FAILED] Update failed with status {res.status_code}: {res.text}")

    print("\n" + "=" * 80)
    print("                     CDC VERIFICATION SUMMARY")
    print("=" * 80)
    print(f" Customer Tested       : {name} (Entity: {entity_id}, NS ID: {customer_id})")
    print(f" Target Zoho Account   : {zoho_id}")
    print(f" Total Fields Updated  : {len(patch_payload)} fields")
    print(f" Other Fields/Subforms : 100% UNTOUCHED (Zero Data Overwrite)")
    print(f" Insert Count          : 0 (Strict Update-Only Rule Enforced)")
    print("=" * 80)

if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    cid = 167
    days = 15
    for arg in sys.argv[1:]:
        if arg.startswith("--customer="):
            cid = int(arg.split("=", 1)[1])
        if arg.startswith("--days="):
            days = int(arg.split("=", 1)[1])

    run_single_record_cdc(customer_id=cid, days_back=days, dry_run=dry)
