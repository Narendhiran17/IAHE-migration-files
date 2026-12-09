# Generalized POC (`./demo/poc/`)

Parameterized NetSuite -> Zoho CRM / Zoho Books POC runner with zero hardcoded customer IDs.

## Commands
```powershell
# Dry run for any NetSuite customer (e.g. 909082 Shoshanah Blaiss or 167 Mariann Sisco)
python poc_migrator.py --customer-id 909082 --dry

# Multi-customer dry run
python poc_migrator.py --customer-ids 909082,167 --dry

# Live POC migration
python poc_migrator.py --customer-id 909082 --finance both --env prod
```
