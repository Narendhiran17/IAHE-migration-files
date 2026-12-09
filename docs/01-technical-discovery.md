# 01 — Technical Discovery & Feasibility Report
## Enterprise Data Migration & CDC Integration Platform (`NetSuite → PostgreSQL → CRM`)

> **Phase:** Sprint 1 — Technical Discovery (Pre-Implementation)  
> **Status:** Draft for Stakeholder & Engineering Approval  
> **Rule:** No application code will be written until architecture, schema, and open decisions are approved.

---

## 1. Executive Summary & Workspace Context

An inspection of the existing workspace (`DATA_MIGRATION_SHARE/`) reveals prior Proof-of-Concept (POC) scripts, field-mapping matrices, and benchmark reports targeting **Oracle NetSuite ERP** as the source and **Zoho CRM** (with some Zoho Books references) as the destination. However, the prior POCs relied on direct/local scripts, SQLite/JSON state files, and unbatched API calls—resulting in severe latency (`105.6s` average ODBC query latency in `benchmark_performance_report.txt`), `1,010` Zoho API credits consumed for a single customer (`1,001` HTTP `400` errors), and hardcoded credentials in legacy POC code (`Netsuite_CDC.py`).

This discovery establishes the **verified facts**, **assumptions**, **unknown requirements**, **technical recommendations**, and **decisions requiring approval** to build a production-grade **NetSuite → PostgreSQL → CRM** platform.

---

## 2. Discovery Breakdown by Technical Domain

### 2.1 NetSuite Connectivity & API Access Requirements

#### Verified Facts
1. **SuiteAnalytics Connect (ODBC — `NetSuite2.com`):**
   - Verified working in this environment via `netsuite_conn.py` using `pyodbc`, `Host=<ACCOUNT_ID>.connect.api.netsuite.com`, `Port=1708`, `ServerDataSource=NetSuite2.com`, and `RoleID=57` (Data Warehouse Integrator).
   - Supports **Token-Based Authentication (TBA)** using a dynamically generated 5-minute HMAC-SHA256 token password (`ACCOUNT_ID&CONSUMER_KEY&TOKEN_ID&nonce&timestamp&sig&HMAC-SHA256`).
   - Exposes relational analytics tables (`customer`, `customeraddressbook`, `entityaddress`, `transaction`, `transactionline`, `item`, `DeletedRecord`, custom records `CUSTOMRECORD_*`, and multi-select `MAP_*` tables).
2. **SuiteTalk REST API & SuiteQL (`/services/rest/query/v1/suiteql`):**
   - Official documentation confirms SuiteQL REST returns up to **3,000 rows per page** (`limit`/`offset`), with a **hard ceiling of 100,000 total rows** per query execution (`offset + limit <= 100,000`).
   - Concurrency is **pooled account-wide** across SuiteTalk REST, SOAP, and RESTlets. Exceeding the pool returns HTTP `429 Too Many Requests` (`CONCURRENCY_LIMIT_EXCEEDED`). Each SuiteCloud Plus license adds 10 concurrent slots.
   - Standard REST record endpoints (`/services/rest/record/v1/...`) support OAuth 2.0 (Client Credentials / M2M or Authorization Code) and TBA.

#### Assumptions
- Production NetSuite account will have **SuiteAnalytics Connect** licensed and **Role 57 (or a dedicated least-privilege integration role)** enabled, alongside **SuiteTalk REST Web Services** and **OAuth 2.0 M2M** (or TBA) for REST/SuiteQL access.

#### Unknown Requirements
- Exact NetSuite concurrency pool limit (base tier vs. SuiteCloud Plus licenses) for the target production account.
- Whether IP allowlisting / VPN / firewall rules restrict port `1708` (ODBC) or REST API access from the planned hosting environment.
- Total production row counts across all 17 candidate entities (only `Vendor = 4,226` was observed in `Architectural_Justification_Staging_vs_Direct_Push.md`).

#### Technical Recommendations
- **Use a hybrid extraction strategy:**
  - **Initial Full Migration & Bulk Joins:** Prefer **SuiteAnalytics Connect (`NetSuite2.com`)** or **keyset-chunked SuiteQL** (sharded by `id` ranges or `lastmodifieddate` windows to bypass the 100k `offset` cap). Note: `benchmark_performance_report.txt` showed `~105s` avg ODBC query latency when running unoptimized joins/queries—queries must be projected to required columns and indexed/filtered by `id` or `lastmodifieddate` ranges.
  - **Targeted Record Enrichment / Writes (if ever needed):** Use SuiteTalk REST API with OAuth 2.0 M2M.

---

### 2.2 Available Record Types & Pilot Entity Discovery

#### Verified Facts
- Existing workspace reports (`mapping_report.md`, `Customer_NetSuite_to_ZohoCRM_Complete_Mapping_Reference.md`, `Architectural_Justification_Staging_vs_Direct_Push.md`) confirm live schema presence for:
  - `customer` (`279` columns observed in `NetSuite2.com`), `customeraddressbook`, `entityaddress`
  - `vendor` (`4,226` records observed)
  - `contact`, `item`, `CustomerNote`, `message`
  - `transaction` (`CustInvc`, `CashSale`, `SalesOrd`, `Estimate`, `CustPymt`, `ItemShip`, `CustCred`, `CustRfnd`) and `transactionline`
  - Custom records (`CUSTOMRECORD_GS_LICENSE_INFORMATION`, etc.) and `MAP_customer_*` tables.
- `Crm Api Names/` contains 21 Zoho CRM module field schemas (`Accounts`, `Contacts`, `Products`, `Invoices`, `Vendors`, `Deals`, `Employee`, `Calls`, `Tasks`, etc.).

#### Entity Data Discovery Matrix (Initial Assessment)

| Entity | NetSuite Source (`NetSuite2.com` / REST) | Primary Extraction Method | Stable Source ID | Modification Tracking | Deletion Tracking | Target CRM Entity | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Customers** | `customer` + `customeraddressbook` + `entityaddress` | ODBC (`NetSuite2.com`) / SuiteQL | `customer.id` | `lastmodifieddate` | `DeletedRecord` (`type='customer'`) + `isinactive` | `Accounts` (Zoho) | **P0 (Pilot)** |
| **Contacts** | `contact` | ODBC / SuiteQL | `contact.id` | `lastmodifieddate` | `DeletedRecord` (`type='contact'`) | `Contacts` | P1 |
| **Vendors** | `vendor` + `vendoraddressbook` | ODBC / SuiteQL | `vendor.id` | `lastmodifieddate` | `DeletedRecord` | `Vendors` | P1 |
| **Items** | `item` | ODBC / SuiteQL | `item.id` | `lastmodifieddate` | `DeletedRecord` | `Products` | P1 |
| **Sales Orders** | `transaction` (`SalesOrd`) + `transactionline` | ODBC / SuiteQL | `transaction.id` + `line` | `lastmodifieddate` | `DeletedRecord` (header only!) | `Sales_Orders` | P2 |
| **Invoices** | `transaction` (`CustInvc`) + `transactionline` | ODBC / SuiteQL | `transaction.id` + `line` | `lastmodifieddate` | `DeletedRecord` (header only!) | `Invoices` | P2 |
| **Employees** | `employee` | ODBC / SuiteQL | `employee.id` | `lastmodifieddate` | `DeletedRecord` / `isinactive` | `Employee` / Users | P2 |
| **Subsidiaries / Locations / Depts / Classes** | `subsidiary`, `location`, `department`, `classification` | ODBC / SuiteQL (Reference) | `id` | `lastmodifieddate` | `isinactive` | Lookup / Reference | P2 (Ref) |
| **Purchase Orders / Bills / Payments / Credit Memos / Inventory / Accounts** | `transaction` (`PurchOrd`, `VendBill`, `CustPymt`, `CustCred`), `inventoryitem`, `account` | ODBC / SuiteQL | `id` | `lastmodifieddate` | `DeletedRecord` | **TBD** (Some archived in `core`/JSONB only; Zoho CRM lacks native modules for Payments/Credit Memos per `mapping_report.md`) | P3 / Out of CRM Scope |

> **Pilot Scope:** Per Section 6, **Customers** (`customer` + child addresses) is the P0 pilot entity. No other entity will be migrated until the Customer pipeline passes full reconciliation and validation.

---

### 2.3 NetSuite Incremental Extraction & Deletion Detection Limitations

#### Verified Facts
1. **No Source WAL:** NetSuite does not expose an internal database WAL or native push CDC stream to external apps.
2. **Timestamp Watermarking (`lastmodifieddate` / `datecreated`):**
   - Supported on core entities (`customer`, `contact`, `vendor`, `item`, `transaction`).
   - **Risk:** Clock skew, long-running NetSuite transactions committing *after* a poll window starts, and same-second ties can cause missed records if using strict `> watermark` without an overlap window.
3. **`DeletedRecord` Table Limitations:**
   - NetSuite logs parent record deletions in `DeletedRecord` (`id`/`recordid`, `type`, `deleteddate`, `deletedby`, `context`).
   - **Critical Limitation 1:** `DeletedRecord` **does not track line-item deletions** inside an edited transaction (e.g., removing a line from a Sales Order or Invoice).
   - **Critical Limitation 2:** `DeletedRecord` **does not have infinite retention**; logs roll off after a retention window.
   - **Critical Limitation 3:** Child sub-records (like an address removed from `customeraddressbook`) may not appear in `DeletedRecord`—the parent `customer.lastmodifieddate` updates instead.

#### Technical Recommendations
- Use **Overlapping Extraction Windows** (e.g., `lastmodifieddate >= watermark - 5 minutes`) combined with **idempotent upsert + content hash comparison** in PostgreSQL (`staging` → `core`).
- Poll `DeletedRecord` on every incremental cycle (e.g., every 5–15 minutes) so events never age out of NetSuite's retention window.
- For child collections (addresses, transaction lines), perform **set-based diffing** in PostgreSQL whenever the parent `lastmodifieddate` changes, and run periodic **nightly/weekly ID-reconciliation scans** (`SELECT id FROM customer`) to catch any silent deletions.

---

### 2.4 CRM Integration Requirements

#### Verified Facts (from `MIGRATION_PACKAGE/` & Official Docs)
- **Confirmed Target CRM:** `MIGRATION_PACKAGE/connectors/zoho_crm.py` and `config/settings.py` confirm **Zoho CRM (REST API v2)** using OAuth 2.0 `refresh_token` (`accounts.zoho.com/oauth/v2/token`, `ZOHO_API_DOMAIN`), with **Zoho Books** (`ZOHO_BOOKS_ORG_ID`) also referenced for invoicing.
- **Proven Domain Safeguards to Carry Forward:**
  - **Outbound Email Suppression (`safeguards/email_guard.py`):** Every `POST`/`PUT`/`PATCH` to Zoho CRM **must** inject `"trigger": []` to suppress CRM workflows/email alerts; non-production environments (`MIGRATION_ENV != "production"`) must mask emails to `@iahe.test`; outbound mail endpoints (`send_mail`, `email_invoice`, singular `/email`) must be blocked at the client layer.
  - **NetSuite Read-Only Guard (`safeguards/read_only_guard.py`):** Lexical SQL sanitizer + cursor proxy rejecting any non-`SELECT` or mutation keyword before `pyodbc` execution.
- **Zoho CRM External ID Mapping (`transformers/account_transformer.py`):**
  - Existing POC maps NetSuite `customer.id` → Zoho `Internal_ID` and `customer.entityid` → Zoho `Net_Suite_ID` (while `mapping_report.md` noted `NS_Internal_ID` / `NS_Raw_JSON` as missing).
- **Zoho CRM API Limits (Official Docs):**
  - Upsert endpoint accepts up to **100 records per batch call** with `duplicate_check_fields`.
  - Costs **1 API credit per 10 records** (max 10 credits per 100-record batch), with a sub-concurrency limit of 10 for batch calls > 10 records, and rolling 24-hour credit limits by edition.
- **Gaps in Legacy `MIGRATION_PACKAGE`:**
  - Uses local `cdc_state.json` and `zoho_tokens_cache.json` instead of PostgreSQL/Redis.
  - `DeltaExtractor` uses strict `lastmodifieddate > watermark` with no overlap window and no `DeletedRecord` polling.
  - `CDCEngine` dispatches 1 record at a time (unbatched) and has no DLQ or PostgreSQL staging/WAL CDC.

#### Unknown Requirements
- Confirm Zoho CRM edition and daily API credit ceiling, and whether Zoho Books is in scope for Sprint 8 or a later phase.
- Confirm whether `Internal_ID` (already used in `account_transformer.py`) is configured as a **Unique** field in Zoho CRM `Accounts` for `duplicate_check_fields` upsert, or if `NS_Internal_ID` will be used.

---

### 2.5 PostgreSQL CDC Architecture

#### Verified Facts
- PostgreSQL 15+ supports native logical decoding via `wal_level = logical`, `CREATE PUBLICATION`, replication slots, and the built-in `pgoutput` plugin.
- **Debezium Server** (standalone Quarkus container, **no Kafka/ZooKeeper required**) can stream `pgoutput` changes directly to **Redis Streams** (`debezium.sink.type=redis`) with offsets stored in Redis (`RedisOffsetBackingStore`), or via HTTP sink.
- **Risk:** If a replication slot consumer dies and does not acknowledge LSNs, PostgreSQL retains WAL segments indefinitely until disk fills (`100%` disk outage).

#### Technical Recommendations
- **Recommended Pattern: Transactional Outbox + Selective Logical Decoding (Debezium Server → Redis Streams):**
  - Only approved business entity changes in `core` (e.g., `core.customers`) or explicit rows written to `cdc.outbox_events` (within the same ACID transaction as `core` upserts) should trigger outbound CRM syncs.
  - Using **Debezium Server (without Kafka)** streaming `cdc.outbox_events` (or `core.*` publication) into **Redis Streams** satisfies Section 7's constraint (*"Do not introduce Kafka, Kubernetes, or additional infrastructure without a documented technical justification"*) while using Redis (already in the stack for Celery) and genuine PostgreSQL WAL logical decoding!
  - Implement a **WAL retention monitor** (`pg_replication_slots` lag & `pg_wal_lsn_diff`) that alerts before disk thresholds are reached.

---

### 2.6 Security Architecture & Critical Risk Found

#### Verified Facts (Workspace Audit)
- **CRITICAL SECURITY FINDING:** Legacy POC file `DATA_MIGRATION_SHARE/Netsuite_CDC.py` (lines 36–38) contains **hardcoded NetSuite user credentials** (`NETSUITE_USER`, `NETSUITE_PASSWORD`) in plain text.

#### Technical Recommendations
1. **Immediate Action:** Rotate the exposed credentials in `Netsuite_CDC.py` and never commit legacy `.env` or credentialed scripts to the new repository.
2. **Database Role Separation:** Create distinct PostgreSQL roles:
   - `app_migrator` (DDL / Alembic migrations only)
   - `app_worker` (DML on `netsuite_raw`, `staging`, `core`, `integration`, `cdc`, `audit`)
   - `cdc_replicator` (`REPLICATION` + `SELECT` on published tables only)
   - `app_readonly` (Read-only for monitoring/BI)
3. **Secrets & Transport:** Store all secrets in environment variables / secret manager (`.env.example` committed, `.env` gitignored); enforce TLS for PostgreSQL, Redis, NetSuite, and CRM connections; mask PII/tokens in structured JSON logs.

---

### 2.7 Technical Risks Summary

| Risk | Severity | Impact | Mitigation |
| :--- | :---: | :--- | :--- |
| **Hardcoded credentials in legacy POCs** | Critical | Unauthorized ERP access | Rotate credentials immediately; enforce `.env.example` + secret scanning. |
| **PostgreSQL WAL disk exhaustion** | High | DB crash if CDC consumer stalls | Monitor `pg_wal_lsn_diff`; configure `max_slot_wal_keep_size` in PostgreSQL; alert on lag. |
| **SuiteQL 100k row limit & ODBC latency** | High | Incomplete extracts or timeouts | Use keyset/ID-range or date-window chunking; project only needed columns. |
| **Zoho CRM API credit exhaustion** | High | Halts live CRM operations | Batch upserts (100 records/call = 10 credits); diff fields before pushing; monitor `X-API-CREDITS-REMAINING`. |
| **Silent line-item / child deletions** | Medium | Stale child records in CRM | Parent-triggered child set-diffing in `core` + periodic full-ID reconciliation. |
| **Missing `NS_Internal_ID` in CRM** | High | Duplicate records on retry | Require `NS_Internal_ID` unique external ID field in CRM before Sprint 8. |

---

## 3. Decisions Requiring Your Approval

Before we begin **Sprint 2 (Architecture & Database Design)** or write any code, please confirm:

1. **Target CRM Confirmation:** Confirm **Zoho CRM** is the official destination CRM (and whether Zoho Books is in scope for later phases).
2. **CRM External ID Field:** Confirm that `NS_Internal_ID` (Unique Text) and `NS_Raw_JSON` (or equivalent) can be added to Zoho CRM `Accounts` (and subsequent modules).
3. **NetSuite Extraction Primary Channel:** Approve using **SuiteAnalytics Connect (`NetSuite2.com` ODBC with Role 57 TBA)** as primary bulk/incremental extractor, with **SuiteQL REST** as a secondary/fallback channel.
4. **PostgreSQL CDC Transport:** Approve **Debezium Server (standalone, no Kafka) → Redis Streams** reading `pgoutput` logical replication on `cdc.outbox_events` / `core` tables, vs. a custom Python `psycopg` `pgoutput` consumer.
5. **Credential Rotation:** Confirm the credentials exposed in legacy `Netsuite_CDC.py` will be rotated and excluded from the new project.
6. **Pilot Scope:** Confirm **Customers (`customer` + `customeraddressbook` + `entityaddress`)** as the sole Sprint 3–8 pilot entity before expanding to Contacts, Vendors, Items, and Transactions.
