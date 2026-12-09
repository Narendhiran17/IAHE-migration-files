import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from netsuite_client import NetSuiteClient

client = NetSuiteClient()
conn = client.get_connection()
cursor = conn.cursor()

print("--- 1. CUSTOMER ROW ---")
cursor.execute("SELECT * FROM customer WHERE id = 167")
cols = [d[0].lower() for d in cursor.description]
row = cursor.fetchone()
print(f"Total columns in customer table: {len(cols)}")
cust_dict = {cols[i]: row[i] for i in range(len(cols))}
for k, v in cust_dict.items():
    if v is not None:
        print(f"  {k}: {v}")

print("\n--- 2. ADDRESSES ---")
cursor.execute("""
    SELECT ab.entity, ab.label, ab.defaultbilling, ab.defaultshipping, 
           a.addr1, a.addr2, a.city, a.state, a.zip, a.country
    FROM customeraddressbook ab
    JOIN customeraddressbookentityaddress a ON ab.addressbookaddress = a.nkey
    WHERE ab.entity = 167
""")
for r in cursor.fetchall():
    print("  Address:", r)

print("\n--- 3. LICENSES ---")
cursor.execute("""
    SELECT l.custrecord_gs_customer, l.custrecord_gs_license_number, 
           s.shortname as state_code, l.custrecord_gs_expire_date, 
           l.custrecord_gs_professional_category
    FROM CUSTOMRECORD_GS_LICENSE_INFORMATION l
    LEFT JOIN state s ON l.custrecord_gs_state = s.id
    WHERE l.custrecord_gs_customer = 167
""")
for r in cursor.fetchall():
    print("  License:", r)

print("\n--- 4. CERTIFICATIONS ---")
cursor.execute("""
    SELECT c.custrecord_certified_customer, c.custrecord_certification,
           l.name as cert_name, c.custrecord_certified_date
    FROM CUSTOMRECORD_CUSTOMER_CERTIFICATION c
    LEFT JOIN CUSTOMLIST_CERTIFICATION_LEVELS l ON c.custrecord_certification = l.id
    WHERE c.custrecord_certified_customer = 167
""")
for r in cursor.fetchall():
    print("  Cert:", r)

print("\n--- 5. TRANSACTIONS / INVOICES ---")
cursor.execute("""
    SELECT id, tranid, trandate, type, foreigntotal, status, memo
    FROM transaction
    WHERE entity = 167
    ORDER BY trandate DESC
""")
txs = cursor.fetchall()
print(f"Total transactions for 167: {len(txs)}")
for r in txs[:10]:
    print("  Tx:", r)

print("\n--- 6. CLASSES REGISTERED / ATTENDED ---")
cursor.execute("""
    SELECT 
        t.id as tran_id, t.tranid, t.trandate, t.type as tran_type,
        tl.item, i.fullname as item_name, i.custitem_start_date, i.custitem_end_date,
        i.custitem_itemclasscode as class_code,
        i.custitem_itemclasscity as city,
        i.custitem_itemclassstate as state,
        t.status as tran_status
    FROM transaction t
    JOIN transactionline tl ON t.id = tl.transaction
    JOIN item i ON tl.item = i.id
    WHERE t.entity = 167 
      AND t.type IN ('CustInvc', 'CashSale')
      AND i.custitem_itemclasscode IS NOT NULL
    ORDER BY t.trandate DESC
""")
classes = cursor.fetchall()
print(f"Total class transactions for 167: {len(classes)}")
for r in classes[:10]:
    print("  Class Tx:", r)

print("\n--- 7. PEI NOTES ---")
cursor.execute("SELECT id, name, custrecord_customer, custrecord_message, custrecord_blocking_message FROM CUSTOMRECORD_PEI WHERE custrecord_customer = 167")
peis = cursor.fetchall()
print(f"Total PEI records for 167: {len(peis)}")
for r in peis:
    print("  PEI:", r)

print("\n--- 8. MESSAGES / EMAILS IN NETSUITE ---")
cursor.execute("""
    SELECT table_name FROM oa_tables 
    WHERE table_name LIKE '%MESSAGE%' OR table_name LIKE '%EMAIL%' OR table_name LIKE '%COMM%' OR table_name LIKE '%ACTIVITY%'
""")
tbls = cursor.fetchall()
print("Matching tables:", [t[0] for t in tbls])

cursor.close()
conn.close()
