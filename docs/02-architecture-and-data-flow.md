# 02 — System Architecture & Data Flow
## Enterprise Data Migration & CDC Integration Platform

---

## 1. High-Level Architecture

The platform follows a **decoupled, staged, event-driven ELT + CDC architecture** with PostgreSQL as the system of record for integration state.

```mermaid
flowchart LR
    subgraph Source["Oracle NetSuite ERP"]
        NS_ODBC["SuiteAnalytics Connect<br/>(NetSuite2.com ODBC)"]
        NS_REST["SuiteTalk REST / SuiteQL"]
    end

    subgraph Platform["Integration Platform (Docker / Python / FastAPI / Celery)"]
        EXT["Module A & C:<br/>Extraction & Change Detection"]
        INIT["Module B:<br/>Initial Migration Engine"]
        XFORM["Module D:<br/>Transformation & Validation"]
        API["FastAPI Control Plane<br/>(Health, Metrics, Replay)"]
    end

    subgraph Postgres["Module E: PostgreSQL Data Platform"]
        RAW["netsuite_raw"]
        STG["staging"]
        CORE["core"]
        INT["integration"]
        CDC_TBL["cdc (outbox_events)"]
        AUD["audit"]
    end

    subgraph CDCPipeline["Module F & G: PostgreSQL CDC → CRM"]
        DBZ["Debezium Server<br/>(pgoutput → Redis Streams)"]
        REDIS["Redis Streams &<br/>Celery Broker"]
        CRM_SYNC["Module G:<br/>CRM Sync Worker (Batched)"]
        DLQ["Dead-Letter Queue<br/>(integration.dlq_events)"]
    end

    subgraph Target["Destination CRM"]
        ZOHO["Zoho CRM REST API<br/>(100-rec Batch Upsert)"]
    end

    NS_ODBC --> EXT
    NS_REST -.-> EXT
    EXT --> INIT
    INIT --> RAW
    RAW --> XFORM
    XFORM --> STG --> CORE
    CORE -->|Same ACID Tx| CDC_TBL
    CDC_TBL -->|WAL Logical Decoding| DBZ
    DBZ --> REDIS
    REDIS --> CRM_SYNC
    CRM_SYNC -->|Upsert w/ NS_Internal_ID| ZOHO
    CRM_SYNC -->|Exhausted Retries| DLQ
    CRM_SYNC -->|Delivery Status| INT
    Platform --> AUD
    API --> Platform
```

---

## 2. Independent Modules (Modules A–G)

| Module | Responsibility | Key Design Principles |
| :--- | :--- | :--- |
| **A. NetSuite Extraction Engine** | Secure TBA/OAuth2 connectivity, chunked extraction (ODBC + SuiteQL), rate-limit handling, raw payload capture. | Read-only SQL guard; exponential backoff + jitter on `429`/network errors; preserves `internal_id`. |
| **B. Initial Migration Engine** | Resumable, batched full loads with configurable batch size and run-level checkpoints. | Idempotent upserts; parent-before-child ordering; reconciles counts & totals before marking `COMPLETED`. |
| **C. NetSuite Change Detection** | Incremental polling (`lastmodifieddate` + overlap window), `DeletedRecord` polling, periodic ID reconciliation. | Never advances checkpoint before PostgreSQL commit; handles same-second timestamp ties. |
| **D. Data Transformation Engine** | Version-controlled mapping rules, type normalization, timezone/UTC conversion, currency/decimal precision, FK resolution. | Pure functions; records both source value and normalized value; fails invalid records to `audit` without halting batch. |
| **E. PostgreSQL Data Platform** | 6-schema separation (`netsuite_raw`, `staging`, `core`, `integration`, `cdc`, `audit`). | Surrogate UUID/BIGINT PKs + immutable `netsuite_id` unique keys; never uses mutable names/emails as identity. |
| **F. PostgreSQL CDC Engine** | `wal_level=logical`, `pgoutput` publication on `cdc.outbox_events`, Debezium Server → Redis Streams. | Selective outbound events only; LSN lag & WAL retention monitoring (`max_slot_wal_keep_size`). |
| **G. CRM Synchronization Engine** | Consumes Redis Streams, batches up to 100 records, maps `NS_ID → PG_ID → CRM_ID`, handles retries & DLQ. | Idempotent upsert via `NS_Internal_ID`; field-level diffing to save API credits; never marks synced until HTTP 200/201 confirmed. |

---

## 3. End-to-End Data Flows

### Process 1: NetSuite → PostgreSQL (Initial & Incremental)

```mermaid
sequenceDiagram
    participant Sched as Celery Beat / CLI
    participant Ext as Extraction Engine
    participant NS as NetSuite (ODBC/REST)
    participant PG as PostgreSQL (raw/staging/core/cdc)

    Sched->>Ext: Trigger Sync (entity=customer, run_id)
    Ext->>PG: Read last durable checkpoint (integration.sync_checkpoints)
    Ext->>NS: Query records WHERE lastmodifieddate >= checkpoint - 5m (chunked)
    NS-->>Ext: Return batch rows
    Ext->>PG: BEGIN TX: Upsert netsuite_raw (with payload_hash)
    Ext->>PG: Validate & transform -> staging -> core.customers
    Ext->>PG: Insert cdc.outbox_events (only if core payload changed)
    Ext->>PG: Update integration.sync_checkpoints & audit.run_logs
    PG-->>Ext: COMMIT TX (Checkpoint advances ONLY after commit)
```

1. **Deduplication & Change Suppression:** When an overlapping window re-fetches an unchanged record, `payload_hash` (SHA-256 of normalized fields) matches `core.customers.payload_hash`, so no `cdc.outbox_events` row is emitted—preventing redundant CRM API calls.
2. **Deletion Flow:** `DeletedRecord` polling detects deleted `customer.id` → marks `core.customers.is_deleted = true` (`deleted_at = NOW()`) → emits `DELETE` / `DEACTIVATE` event to `cdc.outbox_events` according to CRM business rules.

### Process 2: PostgreSQL → CRM (WAL CDC → Batched Delivery)

1. `cdc.outbox_events` receives an `INSERT` inside the `core` transaction.
2. PostgreSQL WAL records the change; **Debezium Server** (`pgoutput`) reads the WAL and pushes the event to **Redis Streams** (`pg-cdc.cdc.outbox_events`).
3. **CRM Sync Worker** reads from Redis Stream consumer group, accumulates a micro-batch (up to 100 records or 2-second window), resolves `integration.entity_mappings` (`netsuite_id ↔ pg_id ↔ crm_id`), and calls Zoho CRM Upsert (`duplicate_check_fields: ["NS_Internal_ID"]`).
4. **Confirmation:** On per-record success, updates `integration.entity_mappings` and `integration.crm_delivery_status = 'DELIVERED'`, then `XACK`s the Redis Stream message.
5. **Failure Isolation:**
   - **Transient errors (`429`, `5xx`, timeout):** Re-queued with exponential backoff + jitter (max 5 attempts).
   - **Permanent validation errors (`400` invalid field/lookup):** Immediately moved to `integration.dlq_events` (`audit.error_logs`) with full diagnostic payload; never retried blindly, never blocks other records, and **never deletes committed `core` data**.

---

## 4. Data Ownership & Conflict Management

| System | Role | Ownership Scope |
| :--- | :--- | :--- |
| **Oracle NetSuite ERP** | Primary Source of Truth | Master ERP entities (`customer`, `vendor`, `item`, `transaction`, financial balances). |
| **PostgreSQL** | Integration Hub & System of State | Raw snapshots, normalized `core` entities, ID mappings, checkpoints, outbox, audit/DLQ. |
| **CRM (Zoho CRM)** | Downstream Consumer | Approved business entities and fields mapped from `core`. |

- **Initial Phase:** Strictly unidirectional (**NetSuite → PostgreSQL → CRM**).
- **Future Bidirectional Guardrails:** Any future CRM → NetSuite/PostgreSQL sync will require explicit field-level ownership matrices, `last_updated_by_system` loop-prevention tags, and optimistic version checks (`row_version`).

---

## 5. Data Quality, Reconciliation & Observability

- **Reconciliation Report (per Run):** Compares NetSuite source count vs. `netsuite_raw`, `staging`, `core`, and `integration.crm_delivery_status` (Inserted, Updated, Unchanged/Skipped, Failed, Duplicate, Orphaned FK), plus monetary totals (`balance`, `overduebalance`) where applicable.
- **Structured JSON Logging:** Every log line includes `run_id`, `entity_name`, `source_record_id`, `event_id`, `stage`, `error_category`, and `timestamp` with automatic PII/secret masking.
- **Health & Metrics Endpoints (FastAPI):** `/health/live`, `/health/ready` (checks PG, Redis, replication slot lag), and `/metrics` (Prometheus-compatible).
