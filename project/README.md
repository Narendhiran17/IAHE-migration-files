# Enterprise Data Migration & CDC Integration Platform
## NetSuite ERP → PostgreSQL → CRM

Production-grade integration platform with a 6-schema PostgreSQL core, WAL-based logical decoding (Debezium Server → Redis Streams), and governed CRM delivery.

## Architecture & Docs
- [Technical Discovery](../docs/01-technical-discovery.md)
- [Architecture & Data Flow](../docs/02-architecture-and-data-flow.md)
- [Database Design](../docs/03-database-design.md)
- [12-Sprint Plan](../docs/04-sprint-plan.md)

## Quick Start (Sprint 2 — Local Dev)
1. Copy `.env.example` to `.env` and fill in local PostgreSQL passwords.
2. Start PostgreSQL (logical replication enabled) & Redis:
   ```bash
   docker compose up -d postgres redis
   ```
3. Run Alembic migrations:
   ```bash
   alembic upgrade head
   ```
4. Start FastAPI control plane:
   ```bash
   uvicorn app.api.main:app --reload
   ```
5. Run tests:
   ```bash
   pytest
   ```
