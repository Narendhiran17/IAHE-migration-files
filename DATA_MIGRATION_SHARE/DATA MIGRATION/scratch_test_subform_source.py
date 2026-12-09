from netsuite_client import NetSuiteClient
from config import BENCHMARK_CUSTOMER_IDS

client = NetSuiteClient()
conn = client.get_connection()
cursor = conn.cursor()
ids_str = ",".join(str(i) for i in BENCHMARK_CUSTOMER_IDS)

print("=== LICENSES FOR 10 BENCHMARK CUSTOMERS ===")
cursor.execute(f"""
    SELECT l.custrecord_gs_customer, l.custrecord_gs_license_number, 
           s.shortname as state_code, l.custrecord_gs_expire_date, 
           l.custrecord_gs_professional_category
    FROM CUSTOMRECORD_GS_LICENSE_INFORMATION l
    LEFT JOIN state s ON l.custrecord_gs_state = s.id
    WHERE l.custrecord_gs_customer IN ({ids_str}) AND l.isinactive = 'F'
""")
rows = cursor.fetchall()
print(f"Total active licenses: {len(rows)}")
for r in rows:
    print(f"Customer {r[0]} | Lic#: {r[1]} | State: {r[2]} | Exp: {r[3]} | ProfCat: {r[4]}")

cursor.close()
conn.close()
