"""
Entry Point: Full Customer POC Migration (R1).
Usage:
    python run_poc.py --customer 3458
"""
import argparse
import sys
import os

# Ensure package importability from DATA MIGRATION or root
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from config.constants import BENCHMARK_CUSTOMER_3458_ID
from poc.full_customer_poc import FullCustomerPOC

def main():
    parser = argparse.ArgumentParser(description="Run Full Customer POC Migration (NetSuite -> Zoho CRM & Books)")
    parser.add_argument("--customer", type=str, default="3458", help="NetSuite Customer Entity ID or Internal ID (default: 3458)")
    args = parser.parse_args()

    # Map entity 3458 to internal ID 167
    cid = 167 if args.customer in ["3458", "167"] else int(args.customer)

    poc = FullCustomerPOC()
    result = poc.run(customer_id=cid)

    if result.get("status") == "success":
        print(f"\n[OK] Customer {args.customer} POC Migration Completed Successfully.")
        sys.exit(0)
    else:
        print(f"\n[FAIL] Customer {args.customer} POC Migration Failed.")
        sys.exit(1)

if __name__ == "__main__":
    main()
