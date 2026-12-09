import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from netsuite_client import NetSuiteClient

client = NetSuiteClient()
conn = client.get_connection()
cursor = conn.cursor()

print("--- INSPECTING Message TABLE ---")
try:
    cursor.execute("SELECT * FROM Message WHERE ROWNUM <= 2")
    cols = [d[0].lower() for d in cursor.description]
    print("Message columns:", cols)
    
    # Query for customer 167 (recipient, entity, etc.)
    cursor.execute("SELECT * FROM Message WHERE entity = 167 OR recipient = 167")
    m_cols = [d[0].lower() for d in cursor.description]
    rows = cursor.fetchall()
    print(f"Messages for 167: {len(rows)}")
    for r in rows[:5]:
        print("  Msg:", {m_cols[i]: r[i] for i in range(len(m_cols))})
except Exception as e:
    print("Error querying Message:", e)

print("\n--- INSPECTING sentEmail TABLE ---")
try:
    cursor.execute("SELECT * FROM sentEmail WHERE ROWNUM <= 2")
    cols = [d[0].lower() for d in cursor.description]
    print("sentEmail columns:", cols)
except Exception as e:
    print("Error querying sentEmail:", e)

cursor.close()
conn.close()
