# IAHE NetSuite to Zoho CRM / Books - Migration Package

A clean, modular, and production-ready data migration pipeline.

---

## 📁 Directory Structure
```
MIGRATION_PACKAGE/
├── .env                  # NetSuite ODBC credentials & Zoho CRM OAuth tokens
├── run.py                # MASTER RUNNER (POC, CDC, Verifier)
├── config/               # Settings & benchmark constants
├── connectors/           # NetSuite ODBC & Zoho CRM API clients
├── safeguards/           # SQL Read-Only Guard & Outbound Email Suppressor
├── transformers/         # Data mapping & field transformations
├── poc/                  # Full customer migration logic (Mariann Sisco)
├── cdc/                  # Change Data Capture (Delta detection & selective PATCH)
├── verifiers/            # 100% Data parity audit suite
└── benchmarking/         # Performance telemetry & latency tracking
```

---

## 🚀 Execution Commands

Open your terminal in this directory (`c:\Users\aswin\OneDrive\Desktop\ODBC\MIGRATION_PACKAGE`):

### 1. Run CDC on 1 Record (Mariann Sisco)
```powershell
python run.py --cdc-single
```
*Checks NetSuite for past 15 days of changes and selectively updates 14 fields on Zoho Account 7422881000009036058 without touching other subforms.*

### 2. Run CDC on All 10 Benchmark Customers
```powershell
python run.py --cdc-10
```
*Checks and updates all 10 benchmark customers, printing a clean audit table.*

### 3. Run Full POC Customer Migration (Mariann Sisco)
```powershell
python run.py --poc
```
*Migrates Customer 3458 along with Subforms (Addresses, Licenses, Certifications), Classes Taken, and Invoices.*

### 4. Run 100% Data Parity Verifier
```powershell
python run.py --verify
```
*Runs 62 automated validation checks to prove zero data loss.*

### 5. Run Everything in One Shot
```powershell
python run.py --all
```
