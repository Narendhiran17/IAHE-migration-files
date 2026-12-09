import sys
import os
import json
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from zoho_crm_client import ZohoCRMClient
from netsuite_client import NetSuiteClient

zoho = ZohoCRMClient()
ns = NetSuiteClient()

account_id = "7422881000009036058"
res = zoho.request("GET", f"Accounts/{account_id}")
zoho_rec = res.json()["data"][0] if res and res.status_code == 200 else {}

conn = ns.get_connection()
cursor = conn.cursor()
cursor.execute("SELECT * FROM customer WHERE id = 167")
cols = [d[0].lower() for d in cursor.description]
r = cursor.fetchone()
ns_rec = {cols[i]: r[i] for i in range(len(cols))}
cursor.close()
conn.close()

print(f"Zoho Account Keys: {len(zoho_rec)}")
print(f"NetSuite Customer Columns: {len(ns_rec)}")

# Print non-null values in Zoho Account
print("\n--- NON-NULL ZOHO ACCOUNT FIELDS ---")
for k, v in sorted(zoho_rec.items()):
    if v is not None and v != "" and v != [] and v != {}:
        if isinstance(v, list) and len(v) > 0 and isinstance(v[0], dict):
            print(f"  {k} (Subform, {len(v)} rows): {v}")
        else:
            print(f"  {k}: {v}")

with open("DATA MIGRATION/account_7422881000009036058_dump.json", "w", encoding="utf-8") as f:
    json.dump(zoho_rec, f, indent=2)

with open("DATA MIGRATION/ns_customer_167_dump.json", "w", encoding="utf-8") as f:
    # Convert dates to str
    clean_ns = {}
    for k, v in ns_rec.items():
        clean_ns[k] = str(v) if v is not None else None
    json.dump(clean_ns, f, indent=2)

print("\nDumped both records to JSON files.")
