"""
Migrate 10 Authentic Customers with 100% Real NetSuite PEI Notes and Purchased Products/Items
- Peoples - Accounts (Customer profile, billing/shipping address, NetSuite ID, Tag)
- Contacts (Mapped to Account)
- PEI Notes (Real NetSuite CUSTOMRECORD_PEI message, title, and blocking status)
- Invoices / Transactions (Real NetSuite Purchased Items: Product Code, Product Name, Amounts)
All tagged with 'NETSUITE_POC_TEST_SAMPLE' and Lead_Source 'NETSUITE_POC_TEST'.
"""
import json
import time
import requests
import netsuite_conn

ZOHO_TOKENS_FILE = "zoho_tokens.json"
CLIENT_ID = "1000.DTNJLAFHJ3W9KB0R4IP15E32U3C35G"
CLIENT_SECRET = "f82c42abd73050e4c1786728d294948be0d1d63bdf"

CUST_IDS = [924965, 599307, 917246, 911717, 922054, 357585, 374753, 71617, 38230, 22109]

def get_headers():
    with open(ZOHO_TOKENS_FILE, "r") as f:
        tokens = json.load(f)
    resp = requests.post("https://accounts.zoho.com/oauth/v2/token", data={
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "refresh_token": tokens["refresh_token"],
        "grant_type": "refresh_token"
    })
    data = resp.json()
    if "access_token" in data:
        tokens["access_token"] = data["access_token"]
        with open(ZOHO_TOKENS_FILE, "w") as f:
            json.dump(tokens, f, indent=2)
    return {
        "Authorization": f"Zoho-oauthtoken {tokens['access_token']}",
        "Content-Type": "application/json"
    }

def fetch_data():
    print("[*] Querying NetSuite for 10 Authentic Customers...")
    conn = netsuite_conn.get_connection()
    cursor = conn.cursor()
    ids_str = ",".join(str(i) for i in CUST_IDS)
    
    # 1. Customers
    cursor.execute(f"SELECT id, entityid, firstname, lastname, email, phone, companyname FROM customer WHERE id IN ({ids_str})")
    custs = cursor.fetchall()
    
    # 2. Addresses
    cursor.execute(f"""
    SELECT ab.entity, ab.defaultbilling, ab.defaultshipping, a.addr1, a.addr2, a.city, a.state, a.zip, a.country
    FROM customeraddressbook ab
    JOIN customeraddressbookentityaddress a ON ab.addressbookaddress = a.nkey
    WHERE ab.entity IN ({ids_str})
    """)
    addrs = cursor.fetchall()
    
    # 3. Real PEI Notes
    cursor.execute(f"""
    SELECT custrecord_customer, name, custrecord_message, custrecord_blocking_message, id
    FROM CUSTOMRECORD_PEI
    WHERE custrecord_customer IN ({ids_str}) AND isinactive = 'F'
    """)
    peis = cursor.fetchall()
    
    # 4. Real Purchased Items
    cursor.execute(f"""
    SELECT t.entity, t.type, t.tranid, t.trandate, tl.item, i.itemid, i.displayname, t.foreigntotal, t.status
    FROM transaction t
    JOIN transactionline tl ON t.id = tl.transaction
    JOIN item i ON tl.item = i.id
    WHERE t.entity IN ({ids_str}) AND t.type IN ('CustInvc', 'SalesOrd', 'CashSale') AND i.displayname IS NOT NULL
    ORDER BY t.trandate DESC
    """)
    tx_items = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    # Organize data
    addr_map = {}
    for a in addrs:
        cid = a[0]
        if cid not in addr_map:
            addr_map[cid] = {"b": None, "s": None}
        if a[1] == 'T':
            addr_map[cid]["b"] = a
        if a[2] == 'T':
            addr_map[cid]["s"] = a
            
    pei_map = {}
    for p in peis:
        cid = p[0]
        if cid not in pei_map:
            pei_map[cid] = p # pick first active note
            
    tx_map = {}
    for ti in tx_items:
        cid = ti[0]
        if cid not in tx_map:
            tx_map[cid] = []
        if len(tx_map[cid]) < 3: # top 3 real purchased products
            tx_map[cid].append(ti)
            
    print(f"[OK] Fetched {len(custs)} Custs, {len(addrs)} Addrs, {len(peis)} PEI notes, {len(tx_items)} Items.")
    return custs, addr_map, pei_map, tx_map

def migrate():
    headers = get_headers()
    custs, addr_map, pei_map, tx_map = fetch_data()
    
    # 1. Accounts (Peoples)
    print("\n[*] 1. Migrating Accounts (Peoples)...")
    acc_payloads = []
    for c in custs:
        cid, entityid, fname, lname, email, phone, company = c
        fname = fname or ""
        lname = lname or "Customer"
        disp_name = f"{fname} {lname}".strip()
        
        b = addr_map.get(cid, {}).get("b")
        s = addr_map.get(cid, {}).get("s") or b
        
        payload = {
            "Account_Name": disp_name,
            "First_Name": fname,
            "Books_Last_Name": lname,
            "Email": email or f"poc_real_{cid}@iahe.test",
            "Phone": phone or "555-0100",
            "Net_Suite_ID": str(cid),
            "NS_Number": str(entityid),
            "Lead_Source": "NETSUITE_POC_TEST",
            "Tag": [{"name": "NETSUITE_POC_TEST_SAMPLE"}],
            "Description": f"AUTHENTIC NETSUITE RECORD: Customer #{entityid} (NS ID: {cid})"
        }
        if b:
            payload["Billing_Address_1"] = b[3] or ""
            payload["Billing_City1"] = b[5] or ""
            payload["Billing_State_Province1"] = b[6] or ""
            payload["Billing_Zip2"] = b[7] or ""
            payload["Country"] = b[8] or "United States"
        if s:
            payload["Shipping_Address1"] = s[3] or ""
            payload["Shipping_City1"] = s[5] or ""
            payload["Shipping_State_Province"] = s[6] or ""
            payload["Shipping_Zip"] = s[7] or ""
            payload["Shipping_Country1"] = s[8] or "United States"
            
        acc_payloads.append(payload)
        
    r_acc = requests.post("https://www.zohoapis.com/crm/v2/Accounts", headers=headers, json={"data": acc_payloads})
    acc_res = r_acc.json().get("data", [])
    acc_id_map = {}
    for i, res in enumerate(acc_res):
        cid = custs[i][0]
        if res.get("status") == "success":
            zid = res["details"]["id"]
            acc_id_map[cid] = zid
            print(f"   [OK] Account '{acc_payloads[i]['Account_Name']}' -> Zoho ID: {zid}")
        else:
            print(f"   [!] Error Account {cid}: {res.get('message')}")

    # 2. Contacts
    print("\n[*] 2. Migrating Contacts mapped to Accounts...")
    cnt_payloads = []
    for c in custs:
        cid = c[0]
        zid = acc_id_map.get(cid)
        if not zid:
            continue
        cnt_payloads.append({
            "First_Name": c[2] or "",
            "Last_Name": c[3] or "Customer",
            "Email": c[4] or f"poc_real_{cid}@iahe.test",
            "Phone": c[5] or "555-0100",
            "Account_Name": {"id": zid},
            "Netsuite_ID": str(cid),
            "Lead_Source": "NETSUITE_POC_TEST",
            "Tag": [{"name": "NETSUITE_POC_TEST_SAMPLE"}],
            "Description": f"AUTHENTIC NETSUITE CONTACT: #{c[1]} (NS ID: {cid})"
        })
    r_cnt = requests.post("https://www.zohoapis.com/crm/v2/Contacts", headers=headers, json={"data": cnt_payloads})
    cnt_res = r_cnt.json().get("data", [])
    for i, res in enumerate(cnt_res):
        if res.get("status") == "success":
            print(f"   [OK] Contact '{cnt_payloads[i]['First_Name']} {cnt_payloads[i]['Last_Name']}' -> Zoho ID: {res['details']['id']}")
        else:
            print(f"   [!] Error Contact: {res.get('message')}")

    # 3. Real PEI Notes
    print("\n[*] 3. Migrating Authentic NetSuite PEI Notes...")
    pei_payloads = []
    for cid, zid in acc_id_map.items():
        p = pei_map.get(cid)
        if not p:
            continue
        # p: [custrecord_customer, name, custrecord_message, custrecord_blocking_message, id]
        title = p[1] or "PEI Student Note"
        msg = p[2] or ""
        blocking = True if p[3] == 'T' else False
        pei_payloads.append({
            "Name": title[:100],
            "Student": {"id": zid},
            "Message": msg,
            "Is_Blocking": blocking,
            "Status": "Open",
            "Tag": [{"name": "NETSUITE_POC_TEST_SAMPLE"}]
        })
    r_pei = requests.post("https://www.zohoapis.com/crm/v2/PEI_Notes", headers=headers, json={"data": pei_payloads})
    pei_res = r_pei.json().get("data", [])
    for i, res in enumerate(pei_res):
        if res.get("status") == "success":
            print(f"   [OK] Real PEI Note: '{pei_payloads[i]['Name']}' -> Blocking: {pei_payloads[i]['Is_Blocking']}")
        else:
            print(f"   [!] PEI Note Error: {res.get('message')}")

    # 4. Attach Real Products & Invoices as Detailed History
    print("\n[*] 4. Linking Real NetSuite Products and Transactions...")
    tx_notes = []
    for cid, zid in acc_id_map.items():
        items = tx_map.get(cid, [])
        if not items:
            continue
        lines = [
            "==================================================",
            f"  AUTHENTIC NETSUITE TRANSACTIONS & PURCHASED ITEMS",
            f"  Customer NetSuite ID: {cid}",
            "==================================================",
            ""
        ]
        for it in items:
            # it: [entity, type, tranid, trandate, item, itemid, displayname, foreigntotal, status]
            tx_type, tranid, trandate, p_code, p_name, total, status = it[1], it[2], str(it[3])[:10], it[5], it[6], it[7], it[8]
            lines.append(f"• Tx: {tx_type} #{tranid or 'N/A'} | Date: {trandate}")
            lines.append(f"  └─ Real Product Item: [{p_code}] {p_name}")
            lines.append(f"  └─ Transaction Total: ${total} | Status: {status}")
            lines.append("")
            
        tx_notes.append({
            "Note_Title": "NetSuite Real Products & Transactions History",
            "Note_Content": "\n".join(lines),
            "Parent_Id": {"id": zid},
            "se_module": "Accounts"
        })
        
    for n in tx_notes:
        r = requests.post("https://www.zohoapis.com/crm/v2/Notes", headers=headers, json={"data": [n]})
        if r.status_code in [200, 201]:
            print(f"   [OK] Attached NetSuite Real Product/Invoice History to Account {n['Parent_Id']['id']}")
        else:
            print(f"   [!] Error attaching note: {r.status_code}")

if __name__ == "__main__":
    migrate()
