"""
Multi-Account Audit Suite for Benchmark Customers.
"""
from typing import List, Dict, Any, Optional
from config.constants import BENCHMARK_CUSTOMER_IDS
from .parity_verifier import ParityVerifier

class AuditSuite:
    def __init__(self, verifier: Optional[ParityVerifier] = None):
        self.verifier = verifier or ParityVerifier()

    def run_benchmark_audit(self, benchmark_ids: List[int] = None) -> Dict[str, Any]:
        ids = benchmark_ids or [167]
        results = {}
        for cid in ids:
            # Look up account ID dynamically if not 167
            acc = self.verifier.crm.search_account(entity_id=str(cid), internal_id=str(cid))
            if acc:
                zid = str(acc["id"])
                res = self.verifier.verify_customer_parity(customer_id=cid, target_account_id=zid)
                results[cid] = res
            else:
                print(f"[!] Benchmark account for NetSuite #{cid} not found in Zoho CRM.")
                results[cid] = {"status": "not_found"}
        return results
