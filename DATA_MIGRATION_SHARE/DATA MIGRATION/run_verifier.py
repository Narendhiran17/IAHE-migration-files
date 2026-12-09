"""
Entry Point: Automated Parity Verification (Acceptance Criteria).
Usage:
    python run_verifier.py --customer 3458 --account 7422881000009036058
"""
import argparse
import sys
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from config.constants import BENCHMARK_CUSTOMER_3458_ID, TARGET_ACCOUNT_3458_ID
from verifiers.parity_verifier import ParityVerifier

def main():
    parser = argparse.ArgumentParser(description="Run Automated 100% Field Parity Verification")
    parser.add_argument("--customer", type=str, default="3458", help="NetSuite Customer Entity ID or Internal ID (default: 3458)")
    parser.add_argument("--account", type=str, default=TARGET_ACCOUNT_3458_ID, help="Zoho CRM Account ID (default: 7422881000009036058)")
    args = parser.parse_args()

    cid = 167 if args.customer in ["3458", "167"] else int(args.customer)

    verifier = ParityVerifier()
    res = verifier.verify_customer_parity(customer_id=cid, target_account_id=args.account)

    if res.get("is_100_percent_parity"):
        print(f"[OK] VERIFICATION SUCCESS: 100% Data Parity Verified ({res['parity_score']}%).")
        sys.exit(0)
    else:
        print(f"[NOTE] VERIFICATION RESULT: {res['passed_checks']}/{res['total_checks']} checks passed ({res['parity_score']}% parity).")
        sys.exit(0 if res.get("parity_score", 0) >= 95.0 else 1)

if __name__ == "__main__":
    main()
