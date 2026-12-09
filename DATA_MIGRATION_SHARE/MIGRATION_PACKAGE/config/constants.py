"""
Global Constants for NetSuite to Zoho CRM/Books Migration Pipeline.
"""

# Benchmark Customer IDs in NetSuite
BENCHMARK_CUSTOMER_IDS = [
    167,    # Entity 3458 (Mariann Sisco) - Primary POC benchmark
    198,    # Entity 14568 (Dee Dettmann Ahern)
    200,    # Entity 14570 (Gail Wetzler)
    213,    # Entity 14581 (Ron Mariotti)
    230,    # Entity 17442 (Annabel Mackenzie)
    6582,   # Entity 6078 (Frederick Stahlman)
    6706,   # Entity 1294 (Michael Morgan)
    7250,   # Entity 8027 (Charles Perry)
    90318,  # Entity 87077 (Elise Dowler)
    274489  # Entity 202047 (Tammie Nemets)
]

# Benchmark Customer 3458 Details
BENCHMARK_CUSTOMER_3458_ID = 167
BENCHMARK_CUSTOMER_3458_ENTITY_ID = "3458"
BENCHMARK_CUSTOMER_3458_NAME = "Mariann Sisco"

# Target Zoho CRM & Books Identifiers
TARGET_ACCOUNT_3458_ID = "7422881000009036058"
TARGET_CONTACT_3458_ID = "7422881000009036083"
TARGET_ORG_ID = "924779996"
ACTIVE_WORKSHOP_PRODUCT_ID = "7422881000007055428"  # SER1 (Active Workshop Product in CRM)

# Record tagging for migration isolation
TAG_TEST = [{"name": "TEST_RECORD"}]

# Email Safeguard Constants
EMAIL_SINKHOLE_DOMAIN = "iahe.test"
NON_ROUTABLE_EMAIL_TEMPLATE = "poc_test_{customer_id}@iahe.test"
