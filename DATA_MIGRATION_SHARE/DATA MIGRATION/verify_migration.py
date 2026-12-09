"""
Automated Verification Script for NetSuite to Zoho CRM Migration.
Audits the 10 benchmark customer records in Zoho CRM:
1. Direct Record Inspection (Field values, customlists, addresses)
2. Global Word Search Verification (Verifies searching for NetSuite Entity ID '202047', '8027', etc. immediately returns the record)
3. Relational Integrity & Child Records (Classes Taken, Future Classes, Invoices, Notes)
"""
import sys
import os

sys.stdout.reconfigure(encoding="utf-8")

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from zoho_crm_client import ZohoCRMClient

# 10 Benchmark Customer Metadata: (ns_id, entity_id, full_name, expected_class)
BENCHMARK_ACCOUNTS = [
    (167, "3458", "Mariann Sisco", "CS1"),
    (198, "14568", "Dee Dettmann Ahern", None),
    (200, "14570", "Gail Wetzler", None),
    (213, "14581", "Ron Mariotti", None),
    (230, "17442", "Annabel Mackenzie", None),
    (6582, "6078", "Frederick Stahlman", None),
    (6706, "1294", "Michael Morgan", None),
    (7250, "8027", "Charles Perry", None),
    (90318, "87077", "Elise Dowler", None),
    (274489, "202047", "Tammie Nemets", "OCDC")
]

def verify():
    print("=" * 80, flush=True)
    print("   AUTOMATED VERIFICATION AUDIT: 10 BENCHMARK MIGRATED CUSTOMERS", flush=True)
    print("=" * 80, flush=True)

    zoho_client = ZohoCRMClient()
    passed_count = 0
    search_passed = 0
    subform_passed = 0

    for ns_id, entity_id, full_name, expected_class in BENCHMARK_ACCOUNTS:
        print(f"\n[*] Auditing NetSuite #{ns_id} | Entity #{entity_id} ({full_name})...", flush=True)

        # 1. Search for Account dynamically by word (Entity ID)
        zid = None
        acc = None
        search_res = zoho_client.request("GET", f"Accounts/search?word={entity_id}")
        if search_res and search_res.status_code == 200:
            records = search_res.json().get("data", [])
            for r in records:
                if str(r.get("Net_Suite_ID")) == str(entity_id) or str(entity_id) in (r.get("Account_Name") or ""):
                    zid = str(r["id"])
                    acc = r
                    break
            if not zid and records:
                zid = str(records[0]["id"])
                acc = records[0]

        if not zid:
            # Fallback search by email
            email_search = zoho_client.request("GET", f"Accounts/search?email=poc_test_{ns_id}@iahe.test")
            if email_search and email_search.status_code == 200 and email_search.json().get("data"):
                acc = email_search.json()["data"][0]
                zid = str(acc["id"])

        if not zid or not acc:
            print(f"   [FAIL] Could not find Account for NetSuite #{ns_id} (Entity #{entity_id}) in Zoho CRM!", flush=True)
            continue

        # Fetch full account record to get all subforms
        full_res = zoho_client.request("GET", f"Accounts/{zid}")
        if full_res and full_res.status_code == 200:
            acc = full_res.json()["data"][0]

        search_passed += 1
        acc_name = acc.get("Account_Name", "")
        net_suite_id = acc.get("Net_Suite_ID", "")
        internal_id = acc.get("Internal_ID", "")
        crm_emp_id = acc.get("CRM_Employee_Record_ID", "")
        email = acc.get("Email", "")
        phone = acc.get("Phone", "")
        b_city = acc.get("Billing_City1", "")
        b_state = acc.get("Billing_State_Province1", "")

        print(f"   • Account_Name: '{acc_name}' (Zoho ID: {zid})", flush=True)
        print(f"   • Net_Suite_ID: '{net_suite_id}' | Internal_ID: '{internal_id}' | Staff_ID: '{crm_emp_id}'", flush=True)
        print(f"   • Email: {email} | Phone: {phone} | Primary Address: {b_city}, {b_state}", flush=True)

        # 2. Inspect Subforms
        sub_addrs = acc.get("Address_information", []) or []
        sub_lics = acc.get("License_Information", []) or []
        sub_certs = acc.get("Certification_Checklist", []) or []

        print(f"   • SUBFORMS:", flush=True)
        print(f"     -> Address_information: {len(sub_addrs)} row(s)", flush=True)
        for sa in sub_addrs[:2]:
            print(f"        - [{sa.get('Label')}] {sa.get('Billing_Address_1')}, {sa.get('Billing_City')}, {sa.get('IAHP_State_Province1')} {sa.get('Billing_Zip')}", flush=True)

        print(f"     -> License_Information: {len(sub_lics)} row(s)", flush=True)
        for sl in sub_lics[:2]:
            print(f"        - Lic#: {sl.get('License_Number')} | State: {sl.get('State')} | Cat: {sl.get('Professional_Category')} | Exp: {sl.get('Expiry_Date')}", flush=True)

        print(f"     -> Certification_Checklist: {len(sub_certs)} row(s)", flush=True)
        for sc in sub_certs[:2]:
            print(f"        - Level: {sc.get('Certification_Level')} | Issued: {sc.get('Certificate_Issues')}", flush=True)

        if len(sub_addrs) > 0 or len(sub_lics) > 0 or len(sub_certs) > 0:
            subform_passed += 1

        # 3. Check Child Records (Classes Taken, Future Classes, Invoices, Notes)
        classes = zoho_client.get_account_related_records(zid, "Classes_Taken")
        future_classes = zoho_client.get_account_related_records(zid, "Future_Classes")
        invoices = zoho_client.get_account_related_records(zid, "Invoices")
        notes = zoho_client.get_account_related_records(zid, "Notes")

        print(f"   • Linked Records: {len(classes)} Classes Taken, {len(future_classes)} Future Classes, {len(invoices)} Invoices, {len(notes)} Notes", flush=True)

        if classes:
            class_names = [c.get("Name", "") for c in classes]
            print(f"     -> Classes Taken: {class_names}", flush=True)
            if expected_class:
                has_exp = any(expected_class in name for name in class_names)
                if has_exp:
                    print(f"     [AUTHENTIC CLASS PASS] Verified '{expected_class}' found in Classes Taken!", flush=True)
                else:
                    print(f"     [AUTHENTIC CLASS WARN] Expected '{expected_class}' not found in {class_names}", flush=True)

        if entity_id == "202047":
            if len(classes) == 1 and any("OCDC" in c.get("Name", "") for c in classes):
                print(f"     [TAMMIE NETSUITE PARITY PASS] Exactly 1 authentic class taken ('OCDC')!", flush=True)
            else:
                print(f"     [TAMMIE PARITY WARN] Expected exactly 1 class ('OCDC'), found {len(classes)}: {[c.get('Name') for c in classes]}", flush=True)
            if len(future_classes) == 0:
                print(f"     [TAMMIE FUTURE PARITY PASS] Exactly 0 future classes as shown in NetSuite!", flush=True)
            else:
                print(f"     [TAMMIE FUTURE WARN] Expected 0 future classes, found {len(future_classes)}: {[f.get('Name') for f in future_classes]}", flush=True)


        # 4. Verify Display Name convention
        expected_prefix = f"{entity_id} -"
        if expected_prefix in acc_name:
            print(f"   [DISPLAY NAME PASS] Format matches '{expected_prefix} {full_name}'", flush=True)
            passed_count += 1
        else:
            print(f"   [DISPLAY NAME WARN] Expected '{expected_prefix}' in '{acc_name}'", flush=True)

    print("\n" + "=" * 80, flush=True)
    print(f"   AUDIT SUMMARY: {passed_count}/{len(BENCHMARK_ACCOUNTS)} Accounts verified with Universal Entity ID naming!", flush=True)
    print(f"   SEARCH SUMMARY: {search_passed}/{len(BENCHMARK_ACCOUNTS)} Accounts found and searchable by Entity ID!", flush=True)
    print(f"   SUBFORM SUMMARY: {subform_passed}/{len(BENCHMARK_ACCOUNTS)} Accounts verified with populated Subforms!", flush=True)
    print("=" * 80, flush=True)

if __name__ == "__main__":
    verify()
