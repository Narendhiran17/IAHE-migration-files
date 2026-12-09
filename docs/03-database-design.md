# 03 — PostgreSQL Database Design
## 6-Schema Integration Platform Architecture

---

## 1. Schema Separation Overview

| Schema | Purpose | Retention / Mutability |
| :--- | :--- | :--- |
| `netsuite_raw` | Exact immutable/versioned JSONB snapshots of NetSuite source records. | Append / Upsert by `(source_system, entity_type, netsuite_id)` with `raw_hash`. |
| `staging` | Cleansed, typed, validated records prior to `core` promotion; isolates validation failures. | Truncated/purged per run or retained 30 days. |
| `core` | Normalized, canonical business entities (`customers`, `customer_addresses`, etc.). | Current state + `row_version`, `payload_hash`, soft-delete flags. |
| `integration` | Cross-system ID mappings (`NS ↔ PG ↔ CRM`), sync checkpoints, migration runs, CRM delivery state, DLQ. | Persistent operational state. |
| `cdc` | Transactional outbox (`outbox_events`) published to PostgreSQL Logical Replication (`pgoutput`). | Partitioned/pruned after confirmed delivery. |
| `audit` | Immutable execution logs, reconciliation reports, error diagnostics, field-level change history. | Append-only (partitioned by month if high volume). |

---

## 2. Core Table Definitions (Pilot: Customers + Platform Control Tables)

### 2.1 `netsuite_raw.raw_records`
Stores raw extracted payloads for full auditability and replayability without re-querying NetSuite.
- `id` (`BIGSERIAL PK`)
- `source_system` (`VARCHAR(32)`, default `'netsuite'`)
- `entity_type` (`VARCHAR(64)`, e.g., `'customer'`)
- `netsuite_id` (`VARCHAR(64)`, NOT NULL)
- `netsuite_last_modified` (`TIMESTAMPTZ`)
- `raw_payload` (`JSONB`, NOT NULL)
- `payload_hash` (`CHAR(64)`, NOT NULL — SHA-256)
- `run_id` (`UUID`, NOT NULL)
- `extracted_at` (`TIMESTAMPTZ`, default `NOW()`)
- **Unique Constraint:** `uq_raw_source_entity_id (source_system, entity_type, netsuite_id)`
- **Indexes:** `idx_raw_entity_lmd (entity_type, netsuite_last_modified)`, GIN index on `raw_payload` only if ad-hoc JSONB querying is needed.

### 2.2 `staging.stg_customers`
Holds validated & normalized customer records for a given `run_id`.
- `id` (`BIGSERIAL PK`)
- `run_id` (`UUID`, NOT NULL)
- `netsuite_id` (`VARCHAR(64)`, NOT NULL)
- `entity_id` (`VARCHAR(128)`) — NetSuite display/account number
- `company_name`, `first_name`, `last_name`, `alt_name`, `email`, `phone`, `mobile_phone`
- `is_person` (`BOOLEAN`), `is_inactive` (`BOOLEAN`), `entity_status` (`VARCHAR(64)`)
- `currency_code` (`CHAR(3)`), `balance` (`NUMERIC(18,4)`), `overdue_balance` (`NUMERIC(18,4)`)
- `addresses_json` (`JSONB`) — Pre-assembled billing/shipping addresses
- `validation_status` (`VARCHAR(20)`: `'VALID'`, `'INVALID'`, `'WARNING'`)
- `validation_errors` (`JSONB`)
- `source_last_modified` (`TIMESTAMPTZ`)
- `staged_at` (`TIMESTAMPTZ`, default `NOW()`)
- **Unique Constraint:** `uq_stg_cust_run_ns (run_id, netsuite_id)`

### 2.3 `core.customers` & `core.customer_addresses`
Normalized canonical entities. **Never uses email or name as identity.**
- `core.customers`:
  - `id` (`UUID PK`, default `gen_random_uuid()`)
  - `netsuite_id` (`VARCHAR(64)`, NOT NULL, **UNIQUE**)
  - `netsuite_entity_id` (`VARCHAR(128)`)
  - `customer_type` (`VARCHAR(16)`: `'COMPANY'` | `'INDIVIDUAL'`)
  - `company_name`, `first_name`, `last_name`, `display_name`
  - `email`, `phone`, `mobile_phone`, `website`
  - `currency_code` (`CHAR(3)`), `balance` (`NUMERIC(18,4)`), `overdue_balance` (`NUMERIC(18,4)`)
  - `is_inactive` (`BOOLEAN`, default `false`)
  - `is_deleted` (`BOOLEAN`, default `false`)
  - `deleted_at` (`TIMESTAMPTZ`)
  - `custom_attributes` (`JSONB`, default `'{}'`) — Versioned storage for mapped custom fields
  - `payload_hash` (`CHAR(64)`, NOT NULL) — Used to suppress no-op CDC events
  - `row_version` (`INTEGER`, default `1`)
  - `source_created_at` (`TIMESTAMPTZ`), `source_updated_at` (`TIMESTAMPTZ`)
  - `created_at` (`TIMESTAMPTZ`), `updated_at` (`TIMESTAMPTZ`)
- `core.customer_addresses`:
  - `id` (`UUID PK`)
  - `customer_id` (`UUID FK -> core.customers(id) ON DELETE CASCADE`)
  - `netsuite_address_id` (`VARCHAR(64)`, NOT NULL)
  - `is_default_billing` (`BOOLEAN`), `is_default_shipping` (`BOOLEAN`)
  - `addr1`, `addr2`, `city`, `state`, `zip`, `country`
  - **Unique Constraint:** `uq_cust_addr (customer_id, netsuite_address_id)`

### 2.4 `integration` Schema (State, Mappings, Checkpoints, DLQ)
- `integration.migration_runs`: Tracks `run_id (UUID PK)`, `run_type` (`INITIAL`, `INCREMENTAL`, `RECONCILE`), `entity_type`, `status`, `started_at`, `completed_at`, `records_extracted`, `records_loaded`, `records_failed`, `reconciliation_summary (JSONB)`.
- `integration.sync_checkpoints`: Tracks `id (SERIAL PK)`, `source_system`, `entity_type`, `checkpoint_type` (`MODIFIED_AT`, `DELETED_AT`, `KEYSET_ID`), `last_watermark_ts (TIMESTAMPTZ)`, `last_source_id (VARCHAR(64))`, `updated_at`, `run_id`. **Unique:** `(source_system, entity_type, checkpoint_type)`.
- `integration.entity_mappings`: Tracks `id (BIGSERIAL PK)`, `entity_type`, `netsuite_id`, `core_id (UUID)`, `crm_system`, `crm_record_id (VARCHAR(128))`, `last_synced_hash (CHAR(64))`, `last_synced_at (TIMESTAMPTZ)`. **Unique:** `(entity_type, netsuite_id, crm_system)`.
- `integration.crm_delivery_status`: Tracks per-event delivery state (`PENDING`, `IN_FLIGHT`, `DELIVERED`, `RETRYING`, `DEAD_LETTER`), `attempt_count`, `next_retry_at`, `last_http_status`, `last_error`.
- `integration.dlq_events`: Stores permanently failed CRM events with `event_id`, `entity_type`, `core_id`, `payload (JSONB)`, `error_category`, `error_message`, `resolved_at`, `resolved_by`.

### 2.5 `cdc.outbox_events` (Logical Replication Target)
- `event_id` (`UUID PK`)
- `aggregate_type` (`VARCHAR(64)`, e.g., `'customer'`)
- `aggregate_id` (`UUID`, NOT NULL — `core.customers.id`)
- `netsuite_id` (`VARCHAR(64)`, NOT NULL)
- `operation` (`VARCHAR(16)`: `'UPSERT'` | `'DELETE'`)
- `payload` (`JSONB`, NOT NULL)
- `payload_hash` (`CHAR(64)`, NOT NULL)
- `created_at` (`TIMESTAMPTZ`, default `NOW()`)

**PostgreSQL Logical Replication Configuration:**
```sql
-- postgresql.conf
-- wal_level = logical
-- max_replication_slots = 4
-- max_wal_senders = 4
-- max_slot_wal_keep_size = '4GB'  -- Prevents disk exhaustion if consumer stalls

CREATE PUBLICATION crm_cdc_pub FOR TABLE cdc.outbox_events;
```

### 2.6 `audit` Schema
- `audit.error_logs`: `id`, `run_id`, `entity_type`, `source_record_id`, `event_id`, `stage` (`EXTRACT`, `TRANSFORM`, `LOAD`, `CRM_SYNC`), `error_category` (`TRANSIENT`, `VALIDATION`, `AUTH`, `RATE_LIMIT`), `error_detail (JSONB)`, `created_at`.
- `audit.reconciliation_reports`: `id`, `run_id`, `entity_type`, `source_count`, `raw_count`, `core_count`, `crm_delivered_count`, `discrepancy_count`, `financial_totals (JSONB)`, `status`, `created_at`.

---

## 3. Transaction Boundaries & Partitioning

- **Transaction Boundary (NetSuite → PostgreSQL):** Each batch (e.g., `100–500` records) executes inside a single PostgreSQL transaction: `netsuite_raw` upsert → `staging` → `core` upsert → `cdc.outbox_events` insert → `sync_checkpoints` update. If any step fails, the batch rolls back cleanly and the checkpoint does **not** advance.
- **Partitioning:** `cdc.outbox_events` and `audit.error_logs` can be range-partitioned monthly by `created_at` once volume exceeds ~1M rows, enabling fast `DROP TABLE` archival without `VACUUM` bloat.
