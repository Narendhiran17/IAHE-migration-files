# Strict Update-Only CDC (`./demo/cdc/`)

Field-level Change Data Capture for NetSuite -> Zoho CRM `Accounts`.

## Strict Rules
- **UPDATE ONLY** changed fields (`PUT /crm/v7/Accounts` with `"trigger": []`).
- **NEVER INSERT** new records if the account is missing in Zoho CRM.
- Logs inactive/deleted/merged edge cases (`isinactive='T'` or missing NetSuite IDs).

## Demo Commands
```powershell
# 1. Dry-run inspection on single customer (e.g. 167 Mariann Sisco or 909082 Shoshanah Blaiss)
python cdc_runner.py --customer-id 167 --dry

# 2. Live single-record CDC update test (1 record)
python cdc_runner.py --customer-id 167 --env prod

# 3. Dry-run + Live batch CDC for the remaining 9 benchmark customers
python cdc_runner.py --remaining-9 --dry
python cdc_runner.py --remaining-9 --env prod
```
