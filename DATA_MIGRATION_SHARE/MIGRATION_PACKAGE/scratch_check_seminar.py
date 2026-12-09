import sys, os
sys.path.insert(0, r"c:\Users\aswin\OneDrive\Desktop\ODBC\MIGRATION_PACKAGE")
from connectors.netsuite_odbc import NetSuiteODBCConnector

odbc = NetSuiteODBCConnector()
q1 = "SELECT count(id) FROM CUSTOMRECORD_SEMINAR_IMPORT WHERE custrecord_semi_studentid = '3458'"
cols1, rows1 = odbc.execute_query(q1)
print("CUSTOMRECORD_SEMINAR_IMPORT count for Student 3458:", rows1[0][0])
