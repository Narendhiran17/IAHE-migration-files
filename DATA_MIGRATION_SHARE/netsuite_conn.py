"""
Reusable NetSuite SuiteAnalytics Connect (ODBC) TBA Connection Module
Provides standard connection using Role 57 (Data Warehouse Integrator) and Token-Based Authentication.
"""

import sys
import time
import secrets
import hmac
import hashlib
import base64
import pyodbc

import os

# Load .env file automatically
def _load_env():
    env_paths = [
        os.path.join(os.path.dirname(__file__), "netsuite_tba", ".env"),
        os.path.join(os.path.dirname(__file__), ".env")
    ]
    for p in env_paths:
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            return p
    return None

_load_env()

# Account & Role Configuration (from Environment)
ACCOUNT_ID       = os.environ.get("NETSUITE_ACCOUNT_ID", "698760")
ROLE_ID          = os.environ.get("NETSUITE_ROLE_ID", "57")   # Data Warehouse Integrator
HOST             = f"{ACCOUNT_ID}.connect.api.netsuite.com"
PORT             = "1708"
DATA_SOURCE      = "NetSuite2.com"

# TBA Keys loaded securely from .env
CONSUMER_KEY     = os.environ.get("NETSUITE_CONSUMER_KEY", "")
CONSUMER_SECRET  = os.environ.get("NETSUITE_CONSUMER_SECRET", "")
TOKEN_ID         = os.environ.get("NETSUITE_TOKEN_ID", "")
TOKEN_SECRET     = os.environ.get("NETSUITE_TOKEN_SECRET", "")

def generate_token_password():
    """Generates a dynamic 5-minute HMAC-SHA256 Token Password required by Oracle NetSuite Connect."""
    nonce = secrets.token_hex(10)
    timestamp = str(int(time.time()))
    
    base_string = f"{ACCOUNT_ID}&{CONSUMER_KEY}&{TOKEN_ID}&{nonce}&{timestamp}"
    key = f"{CONSUMER_SECRET}&{TOKEN_SECRET}".encode("utf-8")
    
    sig_raw = hmac.new(key, base_string.encode("utf-8"), hashlib.sha256).digest()
    sig_b64 = base64.b64encode(sig_raw).decode("utf-8")
    
    return f"{base_string}&{sig_b64}&HMAC-SHA256"

def get_connection(timeout=30):
    """
    Returns an active pyodbc connection to NetSuite2.com authenticated with Role 57 via TBA.
    """
    token_pwd = generate_token_password()
    conn_str = (
        f"DSN=NetSuite;"
        f"CustomProperties=AccountID={ACCOUNT_ID};RoleID={ROLE_ID};"
        f"UID=TBA;"
        f"PWD={{{token_pwd}}};"
    )
    return pyodbc.connect(conn_str, timeout=timeout, autocommit=True)

def print_table_sample(cur, table_name, limit=10, max_fields_per_row=6):
    """Fetches and displays 10 sample records directly in the terminal."""
    try:
        cur.execute(f"SELECT * FROM {table_name} WHERE ROWNUM <= {limit}")
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchall()
        
        print("\n" + "=" * 80)
        print(f"  TABLE: {table_name.upper()} (Found {len(rows)} Records | Total Columns: {len(cols)})")
        print("=" * 80)
        
        if not rows:
            print("  (Table is empty - no records found)")
            return
            
        # Priority column names for clean summary reading
        priority_cols = [
            "id", "entityid", "name", "fullname", "companyname", 
            "firstname", "lastname", "email", "phone", "isinactive", 
            "status", "balance", "amount", "trandate", "type", 
            "cost", "description", "datecreated"
        ]
        
        for idx, row in enumerate(rows, 1):
            row_dict = {col: val for col, val in zip(cols, row) if val is not None and str(val).strip() != ""}
            
            selected = []
            used_keys = set()
            
            # Select priority columns first
            for p in priority_cols:
                for k in row_dict:
                    if k.lower() == p and k not in used_keys:
                        val_str = str(row_dict[k]).strip()
                        if len(val_str) > 28:
                            val_str = val_str[:25] + "..."
                        selected.append(f"{k}: {val_str}")
                        used_keys.add(k)
                        if len(selected) >= max_fields_per_row:
                            break
                if len(selected) >= max_fields_per_row:
                    break
            
            # Fill remaining slots with other non-empty fields
            if len(selected) < max_fields_per_row:
                for k, v in row_dict.items():
                    if k not in used_keys:
                        val_str = str(v).strip()
                        if len(val_str) > 28:
                            val_str = val_str[:25] + "..."
                        selected.append(f"{k}: {val_str}")
                        used_keys.add(k)
                        if len(selected) >= max_fields_per_row:
                            break
                            
            line = " | ".join(selected)
            print(f"  [{idx:>2}] {line}")
            
    except Exception as e:
        print(f"\n[!] Error reading table '{table_name}': {e}")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("=" * 80)
    print("  NETSUITE SUITEANALYTICS (ROLE 57 TBA) - LIVE DATA VIEWER (10 RECORDS)")
    print("=" * 80)
    print("[*] Connecting to NetSuite2.com with Role 57 TBA...", flush=True)
    
    conn = get_connection()
    cur = conn.cursor()
    print("[✓] Connected successfully!\n", flush=True)
    
    # Check if user specified a specific table in command line (e.g. python netsuite_conn.py vendor)
    args = sys.argv[1:]
    if args:
        target_tables = args
    else:
        # Default core tables to display right in terminal
        target_tables = ["vendor", "customer", "contact", "item", "location", "invoice"]
        
    print(f"[*] Fetching 10 sample records for: {', '.join(target_tables)}...\n", flush=True)
    
    for tbl in target_tables:
        print_table_sample(cur, tbl, limit=10, max_fields_per_row=6)
        
    print("\n" + "=" * 80)
    print("[✓] All 10-record samples displayed successfully in terminal!")
    print("Tip: Run 'python netsuite_conn.py <tablename>' to view 10 records for any table.")
    print("     Example: python netsuite_conn.py vendor")
    print("=" * 80)
    
    conn.close()

