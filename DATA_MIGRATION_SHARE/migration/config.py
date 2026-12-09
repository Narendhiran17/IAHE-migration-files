"""
Configuration module for NetSuite -> Zoho CRM migration.
Reads connection and OAuth settings from environment variables,
falling back cleanly to local project .env files only when env vars are unset.
"""
import os

MIGRATION_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(MIGRATION_DIR)
LOGS_DIR = os.path.join(MIGRATION_DIR, "logs")
REPORTS_DIR = os.path.join(MIGRATION_DIR, "reports")
MAPPING_CSV_PATH = os.path.join(ROOT_DIR, "mapping.csv")

os.makedirs(LOGS_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)


def _load_dotenv_fallback():
    """Loads env vars from workspace .env files only if not already set in os.environ."""
    candidates = [
        os.path.join(MIGRATION_DIR, ".env"),
        os.path.join(ROOT_DIR, ".env"),
        os.path.join(ROOT_DIR, "MIGRATION_PACKAGE", ".env"),
    ]
    for path in candidates:
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k not in os.environ:
                    os.environ[k] = v


_load_dotenv_fallback()

# Required access variables (per specification)
NS_ODBC_CONN = os.environ.get("NS_ODBC_CONN", "")
ZOHO_CLIENT_ID = os.environ.get("ZOHO_CLIENT_ID", "")
ZOHO_CLIENT_SECRET = os.environ.get("ZOHO_CLIENT_SECRET", "")
ZOHO_REFRESH_TOKEN = os.environ.get("ZOHO_REFRESH_TOKEN", "")
ZOHO_ACCOUNTS = os.environ.get("ZOHO_ACCOUNTS", "https://accounts.zoho.com").rstrip("/")
ZOHO_API = os.environ.get("ZOHO_API", "https://www.zohoapis.com").rstrip("/")
ZOHO_BOOKS_ORG_ID = os.environ.get("ZOHO_BOOKS_ORG_ID", "926861038")

# Strict dependency load order (parents before children)
LOAD_ORDER = [
    "Products",
    "Accounts",
    "Sales_Orders",
    "Invoices",
    "Staff_Activities",
    "Classes_Taken",
    "Future_Class_Registration",
    "Notes",
    "Triggered_Emails",
]

# Non-curriculum codes excluded from Classes_Taken (kept in Invoices/NS_Raw_JSON)
NON_CURRICULUM_CLASS_CODES = {"CONV/SPE", "UCOVID", "TAMTG", "IAHP MEMBER", "IAHP"}
