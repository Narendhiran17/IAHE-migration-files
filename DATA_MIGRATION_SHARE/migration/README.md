# NetSuite -> Zoho Migration (`migration/`)

Single-customer and batch-ready migration package built from Phase 1-3 discovery.

## Files
- `config.py` — Environment/ODBC/Zoho credentials loader and dependency load order.
- `netsuite.py` — Read-only NetSuite SuiteAnalytics ODBC extractor (no JOINs).
- `zoho.py` — Zoho CRM v7 & Zoho Books v3 clients (`trigger=[]`, retry/backoff, per-record status check, idempotent COQL/upsert dedupe).
- `mapping.py` — Field mappings and module transforms referencing `../mapping.csv`.
- `migrate_customer.py` — Main CLI (`--customer-id <ID> [--dry] [--finance crm|books|both]`).
- `verify.py` — Independent NetSuite vs Zoho CRM reconciliation report generator.

## Usage
```powershell
# Phase 4: Dry run (zero writes)
python migrate_customer.py --customer-id 909082 --dry

# Phase 5: Live run (after approval)
python migrate_customer.py --customer-id 909082 --finance both

# Reconcile counts
python verify.py --customer-id 909082
```
