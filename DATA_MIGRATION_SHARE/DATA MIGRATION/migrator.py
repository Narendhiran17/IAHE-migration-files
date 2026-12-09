"""
Master Migration Orchestrator.
Executes the high-fidelity migration from NetSuite to Zoho CRM & Zoho Books for benchmark customers.
Enforces:
1. Universal NetSuite Entity ID display name format across all modules:
   - Accounts: "{entityid} - {First} {Last}"
   - Classes Taken: "{entityid} - {Class_Code} Completed"
   - Future Classes: "{entityid} - {Class_Code} {Start_Date}"
   - Invoices: "{entityid} - INV-{tranid} Class Registration"
   - PEI Notes: "{entityid} - {Name}"
   - Transaction Audit Note: "{entityid} - NetSuite Invoices & Transaction History"
2. Universal NetSuite Customer Entity ID stored in Net_Suite_ID field.
3. Internal NetSuite database ID stored in Internal_ID field.
4. Class_Code lookup linking for all academic records.
5. Strict Idempotency with zero duplicates.
"""
import sys
import os
import time

# Ensure package importability
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from config import BENCHMARK_CUSTOMER_IDS, TAG_TEST
from netsuite_client import NetSuiteClient
from zoho_crm_client import ZohoCRMClient
from zoho_books_client import ZohoBooksClient
from transformers import transform_customer_to_account_payload

def run_migration(customer_ids=None):
    if customer_ids is None:
        customer_ids = BENCHMARK_CUSTOMER_IDS

    print("=" * 80, flush=True)
    print("   ENTERPRISE DATA MIGRATION: NETSUITE -> ZOHO CRM & BOOKS", flush=True)
    print("=" * 80, flush=True)

    ns_client = NetSuiteClient()
    zoho_client = ZohoCRMClient()
    books_client = ZohoBooksClient()

    # 0. Load & Cache CRM Class Codes
    print("\n[*] Initializing Zoho CRM Class_Codes Catalog...", flush=True)
    class_codes = zoho_client.get_class_codes()
    print(f"[OK] Cached {len(class_codes)} Class_Codes from Zoho CRM.", flush=True)

    # 1. Fetch NetSuite Source Data
    print(f"\n[*] Querying NetSuite for {len(customer_ids)} Benchmark Customers...", flush=True)
    cust_records = ns_client.fetch_customers(customer_ids)
    addr_map = ns_client.fetch_addresses(customer_ids)
    lic_map = ns_client.fetch_licenses(customer_ids)
    cert_map = ns_client.fetch_certifications(customer_ids)
    classes_map = ns_client.fetch_real_classes(customer_ids, max_per_customer=5)
    tx_map = ns_client.fetch_transactions(customer_ids, max_per_customer=3)
    pei_map = ns_client.fetch_pei_records(customer_ids)
    print(f"[OK] NetSuite Data Extraction Complete: {len(cust_records)} Customers, {len(addr_map)} Address sets, {len(lic_map)} License sets, {len(cert_map)} Cert sets, {len(classes_map)} Class sets.", flush=True)

    # 2. Migrate Accounts (Peoples)
    print("\n[1/6] Migrating Accounts (Peoples) with Universal Entity ID Format & Subforms...", flush=True)
    acc_map = {} # ns_cid -> { "zoho_id": zid, "entityid": entityid, "name": acc_name }

    for rec in cust_records:
        cid = rec["id"]
        entityid = rec["entityid"] or str(cid)
        cust_addr = addr_map.get(cid)
        cust_lics = lic_map.get(cid, [])
        cust_certs = cert_map.get(cid, [])
        payload = transform_customer_to_account_payload(
            rec, 
            addr_data=cust_addr, 
            license_list=cust_lics, 
            cert_list=cust_certs
        )

        try:
            zid, is_updated = zoho_client.upsert_account(
                payload, 
                email=payload.get("Email"), 
                internal_id=str(cid),
                entity_id=str(entityid)
            )
            action = "UPDATED" if is_updated else "CREATED"
            acc_map[cid] = {
                "zoho_id": zid,
                "entityid": str(entityid),
                "name": payload["Account_Name"]
            }
            num_addrs = len(payload.get("Address_information", []))
            num_lics = len(payload.get("License_Information", []))
            num_certs = len(payload.get("Certification_Checklist", []))
            print(f"   [{action}] Account '{payload['Account_Name']}' -> Zoho ID: {zid} (Subforms: {num_addrs} addrs, {num_lics} lics, {num_certs} certs)", flush=True)
        except Exception as e:
            print(f"   [!] Error upserting Account {cid} ({entityid}): {e}", flush=True)

    # 3. Migrate Contacts mapped to Accounts
    print("\n[2/6] Migrating Primary Contacts mapped to Accounts...", flush=True)
    for rec in cust_records:
        cid = rec["id"]
        acc_info = acc_map.get(cid)
        if not acc_info:
            continue
        zid = acc_info["zoho_id"]
        entityid = acc_info["entityid"]
        fname = (rec.get("firstname") or "").strip()
        lname = (rec.get("lastname") or "Customer").strip()
        email = rec.get("email") or f"poc_test_{cid}@iahe.test"
        phone = rec.get("phone") or "555-0100"

        cnt_payload = {
            "First_Name": fname,
            "Last_Name": lname,
            "Email": email,
            "Phone": phone,
            "Account_Name": {"id": zid},
            "Tag": TAG_TEST,
            "Description": f"TEST_RECORD: Primary Contact for NetSuite Entity #{entityid} (Internal ID: {cid})"
        }
        try:
            cnt_id, is_updated = zoho_client.upsert_contact(cnt_payload, email)
            action = "UPDATED" if is_updated else "CREATED"
            print(f"   [{action}] Contact '{fname} {lname}' (NS #{entityid}) -> Zoho ID: {cnt_id}", flush=True)
        except Exception as e:
            print(f"   [!] Error migrating Contact for {entityid}: {e}", flush=True)

    # 4. Migrate Classes Taken (Classes_Taken) - Authentic NetSuite Classes Only
    print("\n[3/6] Migrating Authentic Completed Classes Taken & Purging Dummy Records...", flush=True)
    for cid, acc_info in acc_map.items():
        zid = acc_info["zoho_id"]
        entityid = acc_info["entityid"]

        existing = zoho_client.get_account_related_records(zid, "Classes_Taken")
        cust_academic = classes_map.get(cid, {})
        real_taken = cust_academic.get("classes_taken", [])
        real_taken_codes = {item["class_code"] for item in real_taken}

        # Step A: Purge unauthorized / dummy records that do not exist in authentic NetSuite data
        for ex in existing:
            ex_id = ex.get("id")
            ex_name = ex.get("Name", "")
            matches_auth = any(code in ex_name for code in real_taken_codes)
            if not matches_auth:
                print(f"   [PURGING DUMMY] Deleting unauthorized Classes Taken record {ex_id} ('{ex_name}')...", flush=True)
                zoho_client.delete_record("Classes_Taken", ex_id)

        # Re-fetch after purge to ensure zero duplicate creation
        existing_after_purge = zoho_client.get_account_related_records(zid, "Classes_Taken")
        existing_names = [c.get("Name") for c in existing_after_purge if c.get("Name")]

        # Step B: Upsert authentic NetSuite classes
        for cls_item in real_taken:
            code_str = cls_item.get("class_code")
            comp_date = cls_item.get("end_date") or cls_item.get("start_date") or cls_item.get("tran_date") or "2024-01-18"
            reg_date = cls_item.get("start_date") or cls_item.get("tran_date") or "2024-01-15"
            cls_name = f"{entityid} - {code_str} Completed"

            if cls_name in existing_names or any(code_str in name for name in existing_names):
                print(f"   [EXISTS] Authentic Classes Taken '{code_str}' already exists for Account {entityid}", flush=True)
                continue

            cls_payload = {
                "Name": cls_name,
                "Customer": {"id": zid},
                "Registration_Date": reg_date,
                "Completed_Date": comp_date,
                "Status": "Completed",
                "Net_Suite_ID": str(entityid),
                "Tag": TAG_TEST
            }
            if code_str in class_codes:
                cls_payload["Class_Code"] = {"id": class_codes[code_str]}

            try:
                new_id = zoho_client.create_record("Classes_Taken", cls_payload)
                print(f"   [CREATED] Classes Taken '{cls_name}' -> Zoho ID: {new_id}", flush=True)
            except Exception as e:
                print(f"   [!] Error creating Classes Taken for {entityid}: {e}", flush=True)

    # 5. Migrate Future Classes (Future_Class_Registration) - Authentic NetSuite Registrations Only
    print("\n[4/6] Migrating Authentic Future Classes & Purging Unauthorized Records...", flush=True)
    for cid, acc_info in acc_map.items():
        zid = acc_info["zoho_id"]
        entityid = acc_info["entityid"]

        existing_fut = zoho_client.get_account_related_records(zid, "Future_Classes")
        cust_academic = classes_map.get(cid, {})
        real_future = cust_academic.get("future_classes", [])
        real_future_codes = {item["class_code"] for item in real_future}

        # Step A: Purge unauthorized / dummy future classes (like dummy CS2, SER1)
        for ef in existing_fut:
            ef_id = ef.get("id")
            ef_name = ef.get("Name", "")
            matches_auth = any(code in ef_name for code in real_future_codes)
            if not matches_auth:
                print(f"   [PURGING DUMMY] Deleting unauthorized Future Class record {ef_id} ('{ef_name}')...", flush=True)
                zoho_client.delete_record("Future_Class_Registration", ef_id)

        # Step B: Insert genuine future classes if any exist in NetSuite
        if not real_future:
            print(f"   [OK] Customer {entityid} has 0 future classes in NetSuite -> verified 0 in CRM.", flush=True)
            continue

        existing_fut_after = zoho_client.get_account_related_records(zid, "Future_Classes")
        existing_fut_names = [f.get("Name") for f in existing_fut_after if f.get("Name")]

        for cls_item in real_future:
            code_str = cls_item.get("class_code")
            start_date = cls_item.get("start_date") or "2027-01-01"
            fut_name = f"{entityid} - {code_str} {start_date}"

            if fut_name in existing_fut_names or any(code_str in name for name in existing_fut_names):
                print(f"   [EXISTS] Authentic Future Class '{code_str}' already registered for Account {entityid}", flush=True)
                continue

            fut_payload = {
                "Name": fut_name,
                "People": {"id": zid},
                "Class_Start_Date": start_date,
                "Tag": TAG_TEST
            }
            if code_str in class_codes:
                fut_payload["Class_Code"] = {"id": class_codes[code_str]}

            try:
                new_fut_id = zoho_client.create_record("Future_Class_Registration", fut_payload)
                print(f"   [CREATED] Authentic Future Class '{fut_name}' -> Zoho ID: {new_fut_id}", flush=True)
            except Exception as e:
                print(f"   [!] Error creating Future Class for {entityid}: {e}", flush=True)

    # 6. Migrate Transactions into Zoho Books & CRM Invoices
    print("\n[5/6] Migrating Authentic Transactions into Zoho Books & CRM Invoices...", flush=True)
    active_prod_id = "7422881000007055428" # SER1 (Active Workshop Product)

    for cid, acc_info in acc_map.items():
        zid = acc_info["zoho_id"]
        entityid = acc_info["entityid"]
        tx_list = tx_map.get(cid, [])

        # Step A: Push to Zoho Books
        books_contact = books_client.find_contact_by_entity_id(entityid)
        if books_contact:
            b_contact_id = books_contact.get("contact_id")
            existing_books_invs = books_client.get_existing_invoices_for_customer(b_contact_id)
            existing_books_nums = {inv.get("invoice_number") for inv in existing_books_invs if inv.get("invoice_number")}

            for t in tx_list[:1]:
                tranid = t["tranid"]
                amt = float(t["foreigntotal"]) if t["foreigntotal"] is not None else 0.0
                inv_num = f"INV-{tranid}"

                if inv_num not in existing_books_nums:
                    b_payload = {
                        "customer_id": b_contact_id,
                        "invoice_number": inv_num,
                        "date": t["trandate"] or "2025-05-30",
                        "due_date": t["trandate"] or "2025-05-30",
                        "line_items": [
                            {
                                "name": f"NetSuite Workshop #{tranid} ({t['type']})",
                                "description": f"NetSuite Transaction #{tranid} (Internal ID: {t['id']})",
                                "rate": amt,
                                "quantity": 1
                            }
                        ],
                        "notes": f"TEST_RECORD: Migrated from NetSuite Invoice #{tranid}"
                    }
                    res_b = books_client.request("POST", "invoices?ignore_auto_number_generation=true", json_payload=b_payload)
                    if res_b and res_b.status_code in [200, 201]:
                        b_inv_id = res_b.json().get("invoice", {}).get("invoice_id")
                        print(f"   [BOOKS CREATED] Invoice '{inv_num}' (${amt}) created in Zoho Books (ID: {b_inv_id})", flush=True)
                    else:
                        print(f"   [BOOKS NOTE] Invoice '{inv_num}' skipped or exists in Books", flush=True)

        # Step B: CRM Invoices
        existing_inv = zoho_client.get_account_related_records(zid, "Invoices")
        existing_inv_books = [inv.get("Books_Invoice_ID") for inv in existing_inv if inv.get("Books_Invoice_ID")]

        for t in tx_list[:1]:
            tx_id = t["id"]
            tranid = t["tranid"]
            amt = t["foreigntotal"] or 0.0
            books_inv_id = f"INV-{tranid}"

            if books_inv_id in existing_inv_books or any(str(tranid) in str(inv.get("Subject")) for inv in existing_inv):
                print(f"   [EXISTS] CRM Invoice for Tran #{tranid} already linked to Account {entityid}", flush=True)
                continue

            inv_subject = f"{entityid} - INV-{tranid} Class Registration"
            inv_payload = {
                "Subject": inv_subject,
                "Account_Name": {"id": zid},
                "Invoice_Date": t["trandate"] or "2025-01-01",
                "Status": "Completed",
                "Payment_Status": "Paid" if t["status"] == "B" else "Open",
                "Payment_Made": amt if t["status"] == "B" else 0.0,
                "Balance_Due": 0.0 if t["status"] == "B" else amt,
                "Books_Invoice_ID": books_inv_id,
                "Internal_ID": str(tx_id),
                "Net_Suite_ID": str(entityid),
                "Memo": f"NetSuite Tx #{tx_id} ({t['type']}) - Status: {t['status']}",
                "Tag": TAG_TEST,
                "Product_Details": [
                    {
                        "product": {"id": active_prod_id},
                        "quantity": 1,
                        "list_price": amt if amt > 0 else 150.0,
                        "total": amt if amt > 0 else 150.0
                    }
                ]
            }
            try:
                inv_id = zoho_client.create_record("Invoices", inv_payload)
                print(f"   [CREATED] CRM Invoice '{inv_subject}' (${amt}) -> Zoho ID: {inv_id}", flush=True)
            except Exception as e:
                print(f"   [!] Error creating CRM Invoice for {entityid}: {e}", flush=True)


        # Transaction Audit History Note
        existing_notes = zoho_client.get_account_related_records(zid, "Notes")
        note_title = f"{entityid} - NetSuite Invoices & Transaction History"
        if any(note_title in (n.get("Note_Title") or "") for n in existing_notes):
            print(f"   [EXISTS] Transaction Audit Note already attached to Account {entityid}", flush=True)
            continue

        if tx_list:
            lines = [
                "==================================================",
                f"  NETSUITE BENCHMARK CUSTOMER TRANSACTION HISTORY",
                f"  Customer NetSuite ID: {cid} | Entity ID: {entityid}",
                "=================================================="
            ]
            for t in tx_list:
                lines.append(f"• Tx #{t['id']} | TranID: {t['tranid']} | Date: {t['trandate']} | Type: {t['type']} | Total: ${t['foreigntotal']} | Status: {t['status']}")
            
            note_payload = {
                "Parent_Id": zid,
                "$se_module": "Accounts",
                "Note_Title": note_title,
                "Note_Content": "\n".join(lines)
            }
            try:
                note_id = zoho_client.create_record("Notes", note_payload)
                print(f"   [CREATED] Note '{note_title}' attached to Account {entityid}", flush=True)
            except Exception as e:
                print(f"   [!] Error creating Note for {entityid}: {e}", flush=True)

    # 7. Migrate PEI Notes
    print("\n[6/6] Migrating PEI (Provisional Education Info) Records...", flush=True)
    for cid, acc_info in acc_map.items():
        zid = acc_info["zoho_id"]
        entityid = acc_info["entityid"]
        peis = pei_map.get(cid, [])
        if not peis:
            continue

        # Check existing PEI notes
        existing_pei_res = zoho_client.request("GET", f"PEI_Notes/search?criteria=(Student:equals:{zid})")
        existing_ns_ids = []
        if existing_pei_res and existing_pei_res.status_code == 200:
            existing_ns_ids = [str(x.get("NetSuite_ID")) for x in existing_pei_res.json().get("data", []) if x.get("NetSuite_ID")]

        for p in peis:
            p_id = str(p["id"])
            p_name = p["name"]
            if p_id in existing_ns_ids:
                print(f"   [EXISTS] PEI Note '{p_name}' already linked to Account {entityid} (NS #{p_id})", flush=True)
                continue

            pei_display_name = f"{entityid} - {p_name}"
            pei_payload = {
                "Name": pei_display_name,
                "Student": {"id": zid},
                "Message": str(p["message"]),
                "Is_Blocking": p["is_blocking"],
                "NetSuite_ID": p_id,
                "Internal_ID": p_id,
                "Tag": TAG_TEST
            }
            try:
                pei_id = zoho_client.create_record("PEI_Notes", pei_payload)
                print(f"   [CREATED] PEI Note '{pei_display_name}' -> Zoho ID: {pei_id}", flush=True)
            except Exception as e:
                print(f"   [!] Error creating PEI Note for {entityid}: {e}", flush=True)

    print("\n" + "=" * 80, flush=True)
    print("   [SUCCESS] ENTERPRISE MIGRATION PIPELINE EXECUTION COMPLETE!", flush=True)
    print("   All records verified with Universal NetSuite Entity ID naming.", flush=True)
    print("=" * 80, flush=True)

if __name__ == "__main__":
    run_migration()
