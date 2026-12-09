# 05 — Production Deployment & Operations Runbook (Sprint 12)

## 1. Pre-Deployment Checklist
1. **Rotate all credentials** ever used in POCs or chat (NetSuite TBA keys, Zoho OAuth refresh token, PostgreSQL passwords).
2. Populate `.env` on the production host (never commit `.env`):
   - Set `MIGRATION_ENV=production` (disables `@iahe.test` email masking).
   - Configure TLS (`POSTGRES_SSLMODE=require`, HTTPS for FastAPI behind reverse proxy).
3. Verify Zoho CRM `Accounts` has the unique external ID field (`Internal_ID` or `NS_Internal_ID`) matching `ZOHO_CRM_EXTERNAL_ID_FIELD`.

## 2. Deployment Steps
```bash
# 1. Start PostgreSQL (logical WAL enabled) & Redis
docker compose up -d postgres redis

# 2. Apply 6-schema migrations & logical publication
docker compose run --rm api alembic upgrade head

# 3. Start Debezium Server (pgoutput -> Redis Streams), API, and Celery workers
docker compose up -d debezium-server api worker
```

## 3. Backup & Recovery
- **PostgreSQL Logical Backup:**
  ```bash
  pg_dump -h $POSTGRES_HOST -U $POSTGRES_USER -Fc -d $POSTGRES_DB -f backup_$(date +%F).dump
  ```
- **WAL Slot Safety:** Monitor `GET /health/ready` and `integration_pg_wal_lag_bytes`. `max_slot_wal_keep_size=4096MB` prevents WAL disk exhaustion if Debezium stops.
- **DLQ Replay:** Inspect failed CRM deliveries via `GET /api/v1/dlq` and re-enqueue via `POST /api/v1/dlq/{event_id}/replay`.

## 4. Onboarding Next Entities (Post-Customer Sign-Off)
Follow the exact Customers pilot pattern in priority order:
1. **P1:** `Contacts`, `Vendors`, `Items` (`Products`)
2. **P2:** `Sales Orders`, `Invoices`, `Employees`, Reference lookups (`Subsidiaries`, `Locations`, `Departments`, `Classes`)
3. **P3:** Financial/archive-only entities (`Payments`, `Credit Memos`) stored in `core` / `netsuite_raw` without CRM push unless required.
