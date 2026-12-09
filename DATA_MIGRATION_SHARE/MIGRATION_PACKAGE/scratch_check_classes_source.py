import sys, os
sys.path.insert(0, r"c:\Users\aswin\OneDrive\Desktop\ODBC\MIGRATION_PACKAGE")
from connectors.netsuite_odbc import NetSuiteODBCConnector

odbc = NetSuiteODBCConnector()
cid = 167

# Let's check how NetSuite UI populates 'Class Taken (97)'
# In screenshot 3, the columns are:
# REGISTRATION DATE | CLASS CODE (NEW) | COMPLETION DATE
# And sample values:
# 4/2/2026  | ATC   | 10/20/2026
# 3/12/2025 | CSTAC | 2/12/2023
# 4/27/2023 | CSCN1 | 5/21/2017
# 2/20/2023 | BTD23 | 4/25/2023
# 7/11/2022 | NMS   | 7/13/2025
# 12/15/2021| VNANS | 5/15/2022

# Let's search NetSuite transactions for item 'ATC' or 'CSTAC' or 'CSCN1' or 'BTD23'
q = f"""
    SELECT t.id, t.tranid, t.trandate, tl.item, i.itemid, i.custitem_class_code_new
    FROM transactionline tl
    JOIN transaction t ON tl.transaction = t.id
    LEFT JOIN item i ON tl.item = i.id
    WHERE t.entity = {cid}
      AND i.itemid IN ('ATC', 'CSTAC', 'CSCN1', 'BTD23', 'NM5', 'VNANS')
"""
cols, rows = odbc.execute_query(q)
print(f"Transactions found with exact matching items ({len(rows)}):")
for r in rows:
    print(" ", r)
