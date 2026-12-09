"""
Configuration module for Data Migration Pipeline.
Loads settings and credentials from DATA MIGRATION/.env.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, ".env")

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
                    os.environ[key] = val
    return env_vars

ENV = load_env_file(ENV_FILE)

# NetSuite ODBC TBA Configuration
NETSUITE_ACCOUNT_ID = ENV.get("NETSUITE_ACCOUNT_ID", "698760")
NETSUITE_ROLE_ID = int(ENV.get("NETSUITE_ROLE_ID", "57"))
NETSUITE_HOST = ENV.get("NETSUITE_HOST", "698760.connect.api.netsuite.com")
NETSUITE_PORT = int(ENV.get("NETSUITE_PORT", "1708"))
NETSUITE_DATA_SOURCE = ENV.get("NETSUITE_DATA_SOURCE", "NetSuite2.com")
NETSUITE_CONSUMER_KEY = ENV.get("NETSUITE_CONSUMER_KEY", "")
NETSUITE_CONSUMER_SECRET = ENV.get("NETSUITE_CONSUMER_SECRET", "")
NETSUITE_TOKEN_ID = ENV.get("NETSUITE_TOKEN_ID", "")
NETSUITE_TOKEN_SECRET = ENV.get("NETSUITE_TOKEN_SECRET", "")

# Zoho CRM OAuth2 Configuration
ZOHO_CLIENT_ID = ENV.get("ZOHO_CLIENT_ID", "")
ZOHO_CLIENT_SECRET = ENV.get("ZOHO_CLIENT_SECRET", "")
ZOHO_REFRESH_TOKEN = ENV.get("ZOHO_REFRESH_TOKEN", "")
ZOHO_API_DOMAIN = ENV.get("ZOHO_API_DOMAIN", "https://www.zohoapis.com")
ZOHO_TOKENS_CACHE_FILE = os.path.join(BASE_DIR, "zoho_tokens_cache.json")

# Benchmark Customer IDs in NetSuite:
# 167: Entity 3458 (Mariann Sisco)
# 198: Entity 14568 (Dee Dettmann Ahern)
# 200: Entity 14570 (Gail Wetzler)
# 213: Entity 14581 (Ron Mariotti)
# 230: Entity 17442 (Annabel Mackenzie)
# 6582: Entity 6078 (Frederick Stahlman)
# 6706: Entity 1294 (Michael Morgan)
# 7250: Entity 8027 (Charles Perry)
# 90318: Entity 87077 (Elise Dowler)
# 274489: Entity 202047 (Tammie Nemets)
BENCHMARK_CUSTOMER_IDS = [167, 198, 200, 213, 230, 6582, 6706, 7250, 90318, 274489]

# Tag used for live testing and safe identification
TAG_TEST = [{"name": "TEST_RECORD"}]
