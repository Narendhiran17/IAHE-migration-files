import sys, os
sys.path.insert(0, r"c:\Users\aswin\OneDrive\Desktop\ODBC\MIGRATION_PACKAGE")
from connectors.netsuite_odbc import NetSuiteODBCConnector

odbc = NetSuiteODBCConnector()
# Let's search all custom records for 'ATC' or 'CSTAC' or 'BTD23'
q = "SELECT table_name FROM oa_tables WHERE table_name LIKE 'CUSTOMRECORD%'"
cols, rows = odbc.execute_query(q)
print(f"Searching {len(rows)} custom record tables for customer 167...")

for r in rows:
    tbl = r[0]
    # Check if table has a column pointing to entity or customer
    try:
        col_q = f"SELECT column_name FROM oa_columns WHERE table_name = '{tbl}' AND (column_name LIKE '%cust%' OR column_name LIKE '%entity%' OR column_name LIKE '%student%')"
        c_cols, c_rows = odbc.execute_query(col_q)
        matching_cols = [cr[0] for cr in c_rows]
        if matching_cols:
            for mc in matching_cols:
                try:
                    chk_q = f"SELECT count(id) FROM {tbl} WHERE {mc} = 167 OR {mc} = '167' OR {mc} = '3458'"
                    k_cols, k_rows = odbc.execute_query(chk_q)
                    cnt = k_rows[0][0]
                    if cnt > 0:
                        print(f" -> FOUND {cnt} rows in {tbl} (Column: {mc})!")
                except Exception:
                    pass
    except Exception:
        pass

