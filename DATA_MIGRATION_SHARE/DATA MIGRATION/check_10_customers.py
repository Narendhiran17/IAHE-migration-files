import sys, os
sys.path.insert(0, r"c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION")
from config.constants import BENCHMARK_CUSTOMER_IDS
from connectors.netsuite_odbc import NetSuiteODBCConnector

odbc = NetSuiteODBCConnector()
ids_str = ",".join(str(i) for i in BENCHMARK_CUSTOMER_IDS)
query = f"""
    SELECT id, entityid, firstname, lastname, altname, email, phone, lastmodifieddate, datecreated
    FROM customer
    WHERE id IN ({ids_str})
    ORDER BY lastmodifieddate DESC
"""
cols, rows = odbc.execute_query(query)
print(f"Total benchmark records fetched: {len(rows)}")
for r in rows:
    row_dict = dict(zip(cols, r))
    print(f"NS ID: {row_dict['id']} | Entity: {row_dict['entityid']} | Name: {row_dict['altname']} | LastMod: {row_dict['lastmodifieddate']}")

