"""
Sprint 11: Performance / Load Benchmark Test (1,000 Customer records end-to-end).
Verifies batched 100-record CRM dispatch (10 HTTP calls for 1,000 records) and throughput.
"""
import json
import time

import httpx
from sqlalchemy import BigInteger, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from app.config.settings import Settings
from app.connectors.crm.zoho_crm_client import ZohoCRMClient
from app.connectors.postgres.session import Base
from app.extraction.customer_extractor import CustomerExtractor
from app.migration.customer_initial_migrator import CustomerInitialMigrator
from app.synchronization.crm_sync_worker import CRMSyncWorker
from database.schemas.models import OutboxEvent


@compiles(JSONB, "sqlite")
def _p_jsonb(t, c, **kw):
    return "JSON"


@compiles(UUID, "sqlite")
def _p_uuid(t, c, **kw):
    return "CHAR(36)"


@compiles(BigInteger, "sqlite")
def _p_bigint(t, c, **kw):
    return "INTEGER"


class BulkFakeBackend:
    def __init__(self, total: int):
        self.rows = [
            {
                "id": i,
                "entityid": f"CUST-{i}",
                "firstname": f"First{i}",
                "lastname": f"Last{i}",
                "email": f"user{i}@example.com",
                "isperson": "T",
                "balance": "10.00",
            }
            for i in range(1, total + 1)
        ]

    def iter_pages(self, query: str, limit: int = 1000):
        after_id = int(query.split("WHERE id > ")[1].split(" ")[0]) if "WHERE id > " in query else 0
        rem = [r for r in self.rows if int(r["id"]) > after_id]
        if rem:
            yield rem


def test_1000_customer_end_to_end_batched_throughput():
    engine = create_engine(
        "sqlite:///:memory:",
        execution_options={
            "schema_translate_map": {s: None for s in ("netsuite_raw", "staging", "core", "integration", "cdc", "audit")}
        },
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    start = time.perf_counter()
    res = CustomerInitialMigrator(SessionLocal, CustomerExtractor(BulkFakeBackend(1000))).run()
    assert res["records_loaded"] == 1000

    with SessionLocal() as s:
        events = [
            {
                "event_id": str(e.event_id),
                "aggregate_id": str(e.aggregate_id),
                "netsuite_id": e.netsuite_id,
                "operation": e.operation,
                "payload": e.payload,
                "payload_hash": e.payload_hash,
            }
            for e in s.execute(select(OutboxEvent)).scalars().all()
        ]

    http_calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        http_calls["count"] += 1
        body = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={"data": [{"code": "SUCCESS", "details": {"id": f"z_{i}"}} for i in range(len(body["data"]))]},
        )

    settings = Settings(migration_env="development")
    crm = ZohoCRMClient(settings=settings, http_client=httpx.Client(transport=httpx.MockTransport(handler)), access_token="tok")
    crm_res = CRMSyncWorker(SessionLocal, crm, settings=settings).process_batch(events)
    elapsed = time.perf_counter() - start

    assert crm_res["delivered"] == 1000
    assert http_calls["count"] == 10  # 1,000 records / 100 per batch = 10 Zoho API calls
    assert elapsed < 30.0
