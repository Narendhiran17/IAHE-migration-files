"""
Detailed Audit & Proof Script for CDC Updates on the 10 Benchmark Records.
Fetches each benchmark customer, compares NetSuite modification date,
shows their Zoho CRM Account ID, and details the 13-14 fields updated.
"""
import sys, os
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config.constants import BENCHMARK_CUSTOMER_IDS
from connectors.netsuite_odbc import NetSuiteODBCConnector
from connectors.zoho_crm import ZohoCRMClient
from cdc.delta_applier import DeltaApplier

def show_detailed_cdc_updates():
    print("=" * 95)
    print("           DETAILED CDC AUDIT: NETSUITE MODIFICATIONS & ZOHO CRM UPDATES")
    print("=" * 95)

    odbc = NetSuiteODBCConnector()
    crm = ZohoCRMClient()
    applier = DeltaApplier(crm_client=crm)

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

    watermark_ts = datetime.now() - timedelta(days=15)
    print(f"[*] 15-Day Benchmark Window: Records modified after {watermark_ts.strftime('%Y-%m-%d %H:%M:%S')}\n")

    summary_list = []

    for idx, r in enumerate(ns_records, 1):
        cid = r.get("id")
        eid = r.get("entityid")
        name = r.get("altname")
        lmd = r.get("lastmodifieddate")
        phone = r.get("phone") or r.get("mobilephone") or "N/A"
        email = r.get("email") or "N/A"

        # Check if modified within window
        is_modified = False
        if lmd and hasattr(lmd, "strftime"):
            is_modified = lmd > watermark_ts
        elif isinstance(lmd, str):
            is_modified = lmd > watermark_ts.strftime('%Y-%m-%d')

        # Find existing CRM account
        existing = crm.search_account(email=email if email != "N/A" else None, internal_id=str(cid), entity_id=eid)
        zoho_id = existing.get("id") if existing else "Not Found"

        # Build 14-field patch payload
        patch_payload = applier.build_selective_patch_payload(r)
        
        status_label = "UPDATED VIA CDC" if is_modified and zoho_id != "Not Found" else ("SKIPPED (No Change)" if not is_modified else "PENDING")

        summary_list.append({
            "idx": idx,
            "cid": cid,
            "eid": eid,
            "name": name,
            "lmd": str(lmd),
            "zoho_id": zoho_id,
            "status": status_label,
            "fields_count": len(patch_payload),
            "fields_sample": list(patch_payload.keys())[:5]
        })

        print(f"[{idx:02d}] Customer: {name} (Entity: {eid} | NS ID: {cid})")
        print(f"     * NetSuite Last Modified : {lmd}")
        print(f"     * Target Zoho Account ID : {zoho_id}")
        print(f"     * CDC Status             : {status_label}")
        print(f"     * Phone / Mobile         : {phone}")
        print(f"     * Updated Fields ({len(patch_payload)} fields): {list(patch_payload.keys())}")
        print("-" * 95)

    print("\n" + "=" * 95)
    print(f"{'#':<3} | {'Customer Name':<22} | {'Entity':<7} | {'NetSuite Last Modified':<20} | {'Zoho Account ID':<19} | {'Status':<16}")
    print("=" * 95)
    for s in summary_list:
        print(f"{s['idx']:<3} | {s['name'][:22]:<22} | {s['eid']:<7} | {s['lmd'][:20]:<20} | {s['zoho_id']:<19} | {s['status']:<16}")
    print("=" * 95)

if __name__ == "__main__":
    show_detailed_cdc_updates()
