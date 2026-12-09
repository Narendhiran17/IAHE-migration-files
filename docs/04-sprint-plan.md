# 04 — 12-Sprint Implementation Plan
## Enterprise Data Migration & CDC Integration Platform

Each sprint includes explicit **Objectives**, **Technical Tasks**, **Expected Outputs**, **Acceptance Criteria**, **Test Cases**, **Known Risks**, and a **Completion Checklist**.

---

### Sprint 1: Discovery and Requirements *(Current Phase)*
- **Objectives:** Verify NetSuite/CRM/PostgreSQL capabilities, audit existing POCs, identify risks, and lock architecture.
- **Technical Tasks:** Inspect existing workspace artifacts; verify NetSuite ODBC/REST/SuiteQL limits; verify `DeletedRecord` behavior; design 6-schema DB & CDC strategy; document open decisions.
- **Expected Outputs:** `docs/01-technical-discovery.md`, `docs/02-architecture-and-data-flow.md`, `docs/03-database-design.md`, `docs/04-sprint-plan.md`.
- **Acceptance Criteria:** All 12 discovery topics documented with Verified Facts vs. Assumptions separated; stakeholder approval obtained before coding.
- **Test Cases:** Documentation peer review against Section 15 checklist.
- **Known Risks:** Unconfirmed CRM edition/limits; unconfirmed NetSuite production concurrency tier.
- **Completion Checklist:** [x] Docs created | [ ] Stakeholder sign-off received.

---

### Sprint 2: Architecture, Repo Scaffolding & Database Design
- **Objectives:** Initialize modular project structure, Docker Compose (PostgreSQL 16 + Redis 7 + FastAPI), Alembic migrations, and DB role separation.
- **Technical Tasks:** Create folder structure (`app/`, `database/`, `workers/`, `tests/`, `docker/`); create `.env.example`; configure PostgreSQL `wal_level=logical` & `max_slot_wal_keep_size`; write initial Alembic migration for all 6 schemas and DB roles.
- **Expected Outputs:** Working `docker-compose.yml`, Alembic initial revision, SQLAlchemy models, `/health` endpoint.
- **Acceptance Criteria:** `docker compose up` starts PG + Redis cleanly; `alembic upgrade head` creates all 6 schemas; `pg_publication` exists; non-admin `app_worker` cannot `DROP` tables.
- **Test Cases:** Integration test verifying schema existence, unique constraints, and role permissions.
- **Known Risks:** Windows Docker volume permissions or ODBC driver packaging in Linux containers (NetSuite Linux ODBC driver `.tar.gz` must be provisioned in `Dockerfile`).
- **Completion Checklist:** [ ] Repo scaffolded | [ ] Alembic migrations pass | [ ] Roles verified.

---

### Sprint 3: NetSuite Authentication & Extraction Engine (Module A)
- **Objectives:** Build secure, read-only, rate-limit-aware NetSuite connectors (ODBC TBA + SuiteQL REST).
- **Technical Tasks:** Implement `NetSuiteODBCConnector` (TBA HMAC-SHA256, Read-Only SQL guard) and `NetSuiteSuiteQLClient` (OAuth 2.0 M2M / TBA, `429` exponential backoff + jitter); implement chunked keyset/ID-range pagination.
- **Expected Outputs:** `app/connectors/netsuite/` module, unit & contract tests.
- **Acceptance Criteria:** Extracts sample `customer` records without hardcoded secrets; handles simulated `429` and transient timeouts; rejects any non-`SELECT` SQL in ODBC guard.
- **Test Cases:** Unit tests for TBA signature generation, SQL guard (`DROP`/`UPDATE` blocked), `429` retry backoff; live read-only smoke test against sandbox/NetSuite.
- **Known Risks:** NetSuite Linux ODBC driver installation inside Docker container.
- **Completion Checklist:** [ ] Connectors built | [ ] SQL guard tested | [ ] Smoke test passed.

---

### Sprint 4: PostgreSQL Initial Migration Engine (Modules B, D, E)
- **Objectives:** Implement initial full extraction, transformation, validation, and loading for the **Customers** pilot entity.
- **Technical Tasks:** Build `CustomerTransformer` (field mapping, phone/currency/date normalization, address assembly); implement batched `InitialMigrationRunner` (`netsuite_raw` → `staging` → `core.customers` + `core.customer_addresses`) with resumable keyset checkpoints.
- **Expected Outputs:** `app/migration/`, `app/transformation/`, `app/validation/` for Customers.
- **Acceptance Criteria:** Resuming an interrupted migration skips already-committed batches with zero duplicates; invalid records are quarantined in `staging` + `audit.error_logs` without crashing the batch.
- **Test Cases:** Integration test simulating mid-run crash & resume; idempotency test running same batch twice.
- **Known Risks:** Dirty legacy NetSuite addresses or missing emails causing unexpected nulls.
- **Completion Checklist:** [ ] Pilot migration runs | [ ] Resume tested | [ ] Zero duplicates verified.

---

### Sprint 5: Data Validation & Reconciliation
- **Objectives:** Prove 100% data parity and explainable outcomes for every migrated NetSuite Customer.
- **Technical Tasks:** Build `ReconciliationEngine` comparing NetSuite source counts/totals (`balance`, `overduebalance`, active/inactive distribution) against `netsuite_raw`, `staging`, and `core`; generate `audit.reconciliation_reports`.
- **Expected Outputs:** Automated reconciliation runner & JSON/Markdown report generator.
- **Acceptance Criteria:** Every extracted source record is accounted for (`loaded + quarantined = source_count`); financial totals match within `0.00` tolerance.
- **Test Cases:** Integration test with injected invalid/duplicate rows verifying exact reconciliation math.
- **Known Risks:** Floating-point vs. `NUMERIC(18,4)` rounding differences.
- **Completion Checklist:** [ ] Reconciliation report generated | [ ] Pilot parity 100% verified.

---

### Sprint 6: NetSuite Incremental Synchronization (Module C)
- **Objectives:** Implement source-side delta polling (`lastmodifieddate` + 5-min overlap) and `DeletedRecord` tracking.
- **Technical Tasks:** Build `IncrementalSyncEngine` reading `integration.sync_checkpoints`; implement `payload_hash` diffing so unchanged records in overlap windows do not emit CDC events; implement `DeletedRecord` poller + child address set-diffing.
- **Expected Outputs:** Celery periodic task for incremental Customer sync.
- **Acceptance Criteria:** Modifying 1 field in NetSuite updates only that record in `core` and emits 1 `cdc.outbox_events` row; re-running same window emits 0 outbox rows; checkpoint never advances on DB rollback.
- **Test Cases:** Unit/integration tests for overlap deduplication, same-second timestamp ties, deletion propagation, and failed-commit checkpoint preservation.
- **Known Risks:** NetSuite `DeletedRecord` retention window; time zone mismatch between NetSuite session and UTC.
- **Completion Checklist:** [ ] Incremental sync tested | [ ] Deletion polling tested | [ ] Hash suppression verified.

---

### Sprint 7: PostgreSQL CDC Engine (Module F)
- **Objectives:** Enable genuine WAL-based logical decoding from `cdc.outbox_events` to Redis Streams via Debezium Server.
- **Technical Tasks:** Configure Debezium Server container (`pgoutput`, `crm_cdc_pub`, Redis sink + `RedisOffsetBackingStore`); build `CDCEventConsumer` reading Redis Streams with consumer groups (`XREADGROUP` / `XACK`); add WAL slot lag monitor.
- **Expected Outputs:** `docker/debezium/` config, `app/cdc/` consumer, WAL lag health check.
- **Acceptance Criteria:** `INSERT` into `cdc.outbox_events` appears in Redis Stream within <2s; consumer crash & restart replays unacknowledged messages idempotently without data loss.
- **Test Cases:** Integration test killing consumer mid-stream and verifying replay; test verifying non-published internal tables do not emit events.
- **Known Risks:** Replication slot WAL accumulation if Debezium is stopped for extended periods.
- **Completion Checklist:** [ ] Debezium Server running | [ ] Replay verified | [ ] WAL lag alert active.

---

### Sprint 8: CRM Integration Engine (Module G)
- **Objectives:** Deliver approved Customer changes from Redis Streams to Zoho CRM in governed 100-record batches.
- **Technical Tasks:** Implement `ZohoCRMClient` (OAuth 2.0 refresh token, batched Upsert with `duplicate_check_fields: ["NS_Internal_ID"]`, `X-API-CREDITS-REMAINING` tracking); implement `CRMSyncWorker` updating `integration.entity_mappings` and `integration.crm_delivery_status`.
- **Expected Outputs:** `app/connectors/crm/`, `app/synchronization/` worker, contract tests against Zoho CRM schema.
- **Acceptance Criteria:** 100-record batch upsert consumes <= 10 Zoho credits; `crm_delivery_status` only becomes `DELIVERED` after confirmed 200/201; duplicate pushes do not create duplicate CRM Accounts.
- **Test Cases:** Contract tests using `Crm Api Names/Accounts_FIELDS_WITH_VALUES (3).json`; integration test with mocked Zoho `429` and `400` responses; live sandbox test on pilot customer.
- **Known Risks:** Missing `NS_Internal_ID` field in Zoho CRM; Zoho sub-concurrency limit (10) exceeded under parallel workers.
- **Completion Checklist:** [ ] Batched upsert works | [ ] Mapping table updated | [ ] Pilot customer synced end-to-end.

---

### Sprint 9: Retry, Recovery & Dead-Letter Handling
- **Objectives:** Harden error classification, exponential backoff, DLQ isolation, and manual replay APIs.
- **Technical Tasks:** Implement error classifier (`TRANSIENT` vs `PERMANENT_VALIDATION` vs `AUTH`); route exhausted/400 errors to `integration.dlq_events`; build FastAPI `/api/v1/dlq/replay` and `/api/v1/runs/{id}/reprocess` endpoints.
- **Expected Outputs:** `app/retry/`, `app/api/dlq.py`, replay CLI/endpoints.
- **Acceptance Criteria:** Permanent `400` validation errors move to DLQ on attempt 1 (0 wasted retries); transient `503`/`429` retry with backoff + jitter; DLQ replay successfully delivers after payload fix.
- **Test Cases:** Chaos/fault-injection tests for NetSuite downtime, Postgres disconnect, Zoho `400`/`429`/`500`, and worker SIGKILL.
- **Known Risks:** Infinite retry loops if error classification is too broad.
- **Completion Checklist:** [ ] Error classifier tested | [ ] DLQ replay verified | [ ] Zero silent drops.

---

### Sprint 10: Monitoring & Observability
- **Objectives:** Provide full visibility into pipeline health, throughput, lag, and API credit consumption.
- **Technical Tasks:** Implement structured JSON logging with PII/secret masking (`run_id`, `entity_name`, `source_record_id`, `event_id`); expose Prometheus `/metrics` (records processed/failed, API latency, WAL lag bytes, DLQ count, Zoho credits remaining).
- **Expected Outputs:** `app/monitoring/`, structured logger, health & metrics endpoints.
- **Acceptance Criteria:** Zero plain-text tokens/emails/passwords in logs; `/health/ready` fails if PG replication slot is inactive or lag > threshold.
- **Test Cases:** Log redaction unit test; metrics scrape verification.
- **Known Risks:** High-cardinality labels in Prometheus metrics if `source_record_id` is used as a metric label (keep IDs in logs, not metric labels).
- **Completion Checklist:** [ ] PII masking verified | [ ] Metrics exposed | [ ] Lag alerts configured.

---

### Sprint 11: Security & Performance Testing
- **Objectives:** Validate security posture and benchmark throughput under realistic enterprise volumes.
- **Technical Tasks:** Run security audit (secret scanning, SQL injection tests, TLS verification, least-privilege DB role audit); run load tests (e.g., 10,000+ simulated Customer records end-to-end) measuring ODBC extraction rate, PG upsert TPS, Debezium lag, and Zoho credit efficiency.
- **Expected Outputs:** Security audit checklist, load test report.
- **Acceptance Criteria:** 0 critical/high security findings; batched CRM sync sustains target throughput within Zoho daily credit & concurrency caps.
- **Test Cases:** `pytest` security & load test suite.
- **Known Risks:** NetSuite ODBC throughput bottleneck on large joins.
- **Completion Checklist:** [ ] Security audit passed | [ ] Load test benchmarks met.

---

### Sprint 12: Production Deployment & Entity Expansion
- **Objectives:** Deploy the Customer pipeline to production, validate post-launch reconciliation, and onboard next entities (Contacts, Vendors, Items, Sales Orders, Invoices).
- **Technical Tasks:** Productionize Docker deployment & TLS; configure automated DB backups (`pg_dump` / WAL archiving); execute production Customer initial migration + reconciliation sign-off; enable incremental CDC; replicate pattern for P1/P2 entities.
- **Expected Outputs:** Production runbook, backup/restore verification, signed-off Customer production reconciliation report.
- **Acceptance Criteria:** Production Customer count & totals reconciled 100%; incremental CDC running stably for 48+ hours with zero unhandled DLQ spikes.
- **Test Cases:** Backup restore drill in staging; production smoke & reconciliation checks.
- **Known Risks:** Production data anomalies not present in sandbox.
- **Completion Checklist:** [ ] Prod deployed | [ ] Backup/restore tested | [ ] Customer sign-off complete.
