"""
Environment Settings & Credentials Configuration.
Loads settings from .env file and environment variables.
"""
import os
import sys

def find_env_file():
    candidates = [
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"),
        os.path.join(os.getcwd(), ".env"),
        os.path.join(os.getcwd(), "DATA MIGRATION", ".env"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[0]

def load_env_file(filepath):
    env_vars = {}
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip('"').strip("'")
                    env_vars[key] = val
                    if key not in os.environ:
                        os.environ[key] = val
    return env_vars

ENV_FILE = find_env_file()
ENV = load_env_file(ENV_FILE)

# Migration Environment
MIGRATION_ENV = os.environ.get("MIGRATION_ENV", "development").lower()

# NetSuite SuiteAnalytics Connect (ODBC TBA) Configuration
NETSUITE_ACCOUNT_ID = os.environ.get("NETSUITE_ACCOUNT_ID", ENV.get("NETSUITE_ACCOUNT_ID", "698760"))
NETSUITE_ROLE_ID = int(os.environ.get("NETSUITE_ROLE_ID", ENV.get("NETSUITE_ROLE_ID", "57")))
NETSUITE_HOST = os.environ.get("NETSUITE_HOST", ENV.get("NETSUITE_HOST", "698760.connect.api.netsuite.com"))
NETSUITE_PORT = int(os.environ.get("NETSUITE_PORT", ENV.get("NETSUITE_PORT", "1708")))
NETSUITE_DATA_SOURCE = os.environ.get("NETSUITE_DATA_SOURCE", ENV.get("NETSUITE_DATA_SOURCE", "NetSuite2.com"))
NETSUITE_CONSUMER_KEY = os.environ.get("NETSUITE_CONSUMER_KEY", ENV.get("NETSUITE_CONSUMER_KEY", ""))
NETSUITE_CONSUMER_SECRET = os.environ.get("NETSUITE_CONSUMER_SECRET", ENV.get("NETSUITE_CONSUMER_SECRET", ""))
NETSUITE_TOKEN_ID = os.environ.get("NETSUITE_TOKEN_ID", ENV.get("NETSUITE_TOKEN_ID", ""))
NETSUITE_TOKEN_SECRET = os.environ.get("NETSUITE_TOKEN_SECRET", ENV.get("NETSUITE_TOKEN_SECRET", ""))

# Zoho CRM Configuration
ZOHO_CLIENT_ID = os.environ.get("ZOHO_CLIENT_ID", ENV.get("ZOHO_CLIENT_ID", ""))
ZOHO_CLIENT_SECRET = os.environ.get("ZOHO_CLIENT_SECRET", ENV.get("ZOHO_CLIENT_SECRET", ""))
ZOHO_REFRESH_TOKEN = os.environ.get("ZOHO_REFRESH_TOKEN", ENV.get("ZOHO_REFRESH_TOKEN", ""))
ZOHO_API_DOMAIN = os.environ.get("ZOHO_API_DOMAIN", ENV.get("ZOHO_API_DOMAIN", "https://www.zohoapis.com"))

# Zoho Books Configuration
ZOHO_BOOKS_ORG_ID = os.environ.get("ZOHO_BOOKS_ORG_ID", ENV.get("ZOHO_BOOKS_ORG_ID", "924779996"))

# State and Cache Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZOHO_TOKENS_CACHE_FILE = os.path.join(BASE_DIR, "zoho_tokens_cache.json")
CDC_STATE_FILE = os.path.join(BASE_DIR, "cdc", "cdc_state.json")
