"""
================================================================================
IAHE NetSuite to Zoho CRM / Books - Master Single Customer Deep Migrator
================================================================================
Performs an exhaustive migration of a SINGLE NetSuite Customer record and ALL 
its child/related relational data into Zoho CRM and Zoho Books:
  1. Main Account Profile (14+ Demographics & Core Fields)
  2. Address Information (Multi-Address Subform: Billing & Shipping)
  3. Professional Licenses (License Subform: State, Number, Expiration)
  4. Certification Checklists (Certification Subform: Track, Requirements)
  5. Primary Contact Record (Associated with Account)
  6. Classes Taken (Academic History: Course Codes, Dates, Locations)
  7. Future Class Registrations (Upcoming Workshops)
  8. Invoices & Sales Orders (Class Registrations & Books Finance Sync)
  9. Transaction Audit History Note (Complete Ledger Summary)
 10. Educational & PEI Notes (Admin observations)
 11. Historical Communication & Emails (/actions/associate_email with ZERO outbound emails)
================================================================================
"""
import sys
import os
import time
import argparse
from typing import Dict, Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from poc.full_customer_poc import FullCustomerPOC

def run_deep_customer_migration(customer_internal_id: int = 167):
    print("=" * 85)
    print(f"      STARTING EXHAUSTIVE DATA MIGRATION FOR NETSUITE CUSTOMER #{customer_internal_id}")
    print("=" * 85)
    poc = FullCustomerPOC()
    result = poc.run(customer_id=customer_internal_id)
    print("=" * 85)
    print(f"[*] MIGRATION FINISHED FOR CUSTOMER #{customer_internal_id}")
    print(f"    - Target Zoho CRM Account ID : {result.get('zoho_account_id')}")
    print(f"    - Execution Status           : {result.get('status').upper()}")
    print(f"    - Total Time Elapsed         : {result.get('elapsed_seconds')} seconds")
    print("=" * 85)
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Deep Single Customer Migrator")
    parser.add_argument("--id", type=int, default=167, help="NetSuite Customer Internal ID (default: 167 - Mariann Sisco)")
    args = parser.parse_args()

    run_deep_customer_migration(customer_internal_id=args.id)
