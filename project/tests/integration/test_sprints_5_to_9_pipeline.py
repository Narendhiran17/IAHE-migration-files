"""
Integration tests covering Sprints 5, 6, 7, 8, and 9 end-to-end:
- Sprint 5: CustomerReconciliationService (PASS & DISCREPANCY)
- Sprint 6: CustomerIncrementalSync (updates, hash suppression, DeletedRecord)
- Sprint 7: Debezium Redis Stream consumer & parser
- Sprint 8 & 9: ZohoCRMClient, CRMSyncWorker, Retry & DLQ isolation
"""
from datetime import datetime, timezone
from decimal import Decimal
import json
import uuid

import httpx
from sqlalchemy import BigInteger, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from app.cdc.stream_consumer import RedisCDCStreamConsumer, parse_debezium_outbox_message
from app.config.settings import Settings
from app.connectors.crm.zoho_crm_client import ZohoCRMClient
from app.connectors.postgres.session import Base
from app.extraction.customer_extractor import CustomerExtractor
from app.migration.customer_initial_migrator import CustomerInitialMigrator
from app.synchronization.crm_sync_worker import CRMSyncWorker
from app.synchronization.incremental_sync import CustomerIncrementalSync
from app.validation.reconciliation import CustomerReconciliationService
from database.schemas.models import (
    CoreCustomer,
    CrmDeliveryStatus,
    DlqEvent,
    EntityMapping,
    OutboxEvent,
)


@compiles(JSONB, "sqlite")
def _c_jsonb(t, c, **kw):
    return "JSON"


@compiles(UUID, "sqlite")
def _c_uuid(t, c, **kw):
    return "CHAR(36)"


@compiles(BigInteger, "sqlite")
def _c_bigint(t, c, **kw):
    return "INTEGER"


def _make_session_factory():
    engine = create_engine(
        "sqlite:///:memory:",
        execution_options={
            "schema_translate_map": {s: None for s in ("netsuite_raw", "staging", "core", "integration", "cdc", "audit")}
        },
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


class FakeIncrementalBackend:
    def __init__(self, mod_rows=None, del_rows=None):
        self.mod_rows = mod_rows or []
        self.del_rows = del_rows or []

    def iter_pages(self, query: str, limit: int = 1000):
        if "FROM DeletedRecord" in query:
            if self.del_rows:
                yield self.del_rows
        elif "WHERE id > " in query:
            after_id = int(query.split("WHERE id > ")[1].split(" ")[0])
            rows = [r for r in self.mod_rows if int(r["id"]) > after_id]
            if rows:
                yield rows
        else:
            if self.mod_rows:
                yield self.mod_rows


def test_reconciliation_and_incremental_sync_with_deletions():
    SessionLocal = _make_session_factory()
    initial_rows = [
        {"id": 1, "entityid": "C1", "firstname": "Ana", "lastname": "Lee", "balance": "10.50", "overduebalance": "2.00"},
        {"id": 2, "entityid": "C2", "firstname": "Bob", "lastname": "Ray", "balance": "20.00", "overduebalance": "0.00"},
    ]
    ext = CustomerExtractor(backend=FakeIncrementalBackend(mod_rows=initial_rows))
    res = CustomerInitialMigrator(SessionLocal, ext).run()
    run_id = uuid.UUID(res["run_id"])

    with SessionLocal() as s:
        with s.begin():
            recon = CustomerReconciliationService().reconcile_run(
                s,
                run_id=run_id,
                source_count=2,
                source_balance_total=Decimal("30.50"),
                source_overdue_total=Decimal("2.00"),
            )
            assert recon["status"] == "PASS"
            assert recon["discrepancy_count"] == 0

    # Incremental: C1 unchanged, C2 deleted in DeletedRecord
    inc_ext = CustomerExtractor(
        backend=FakeIncrementalBackend(
            mod_rows=[{**initial_rows[0], "lastmodifieddate": "2026-12-03 10:00:00"}],
            del_rows=[{"recordid": 2, "type": "customer", "deleteddate": "2026-12-03 10:05:00"}],
        )
    )
    inc_res = CustomerIncrementalSync(SessionLocal, inc_ext).run_incremental_cycle()
    assert inc_res["records_unchanged"] == 1
    assert inc_res["records_loaded"] == 0
    assert inc_res["records_deleted"] == 1

    with SessionLocal() as s:
        c2 = s.execute(select(CoreCustomer).where(CoreCustomer.netsuite_id == "2")).scalar_one()
        assert c2.is_deleted is True
        ops = [o.operation for o in s.execute(select(OutboxEvent)).scalars().all()]
        assert ops.count("DELETE") == 1


def test_debezium_redis_parser_and_consumer_acks():
    ev_id = str(uuid.uuid4())
    agg_id = str(uuid.uuid4())
    raw_msg = {
        b"value": json.dumps(
            {
                "payload": {
                    "op": "c",
                    "after": {
                        "event_id": ev_id,
                        "aggregate_type": "customer",
                        "aggregate_id": agg_id,
                        "netsuite_id": "167",
                        "operation": "UPSERT",
                        "payload": json.dumps({"netsuite_id": "167", "display_name": "Mariann"}),
                        "payload_hash": "a" * 64,
                    },
                }
            }
        ).encode("utf-8")
    }
    parsed = parse_debezium_outbox_message(raw_msg)
    assert parsed is not None
    assert parsed["event_id"] == ev_id
    assert parsed["payload"]["netsuite_id"] == "167"

    class FakeRedis:
        def __init__(self):
            self.acked = []

        def xgroup_create(self, *a, **kw):
            return True

        def xreadgroup(self, **kw):
            return [("pg-cdc.cdc.outbox_events", [(b"1-0", raw_msg)])]

        def xack(self, stream, group, *ids):
            self.acked.extend(ids)

    r = FakeRedis()
    received = []
    consumer = RedisCDCStreamConsumer(r)
    count = consumer.poll_and_process(handler=lambda evs: received.extend(evs))
    assert count == 1
    assert len(received) == 1
    assert r.acked == [b"1-0"]


def test_crm_sync_worker_delivers_batches_and_routes_400_to_dlq():
    SessionLocal = _make_session_factory()
    ev_ok = {
        "event_id": str(uuid.uuid4()),
        "aggregate_id": str(uuid.uuid4()),
        "netsuite_id": "100",
        "operation": "UPSERT",
        "payload_hash": "b" * 64,
        "payload": {"netsuite_id": "100", "display_name": "Good Co", "email": "good@example.com"},
    }
    ev_bad = {
        "event_id": str(uuid.uuid4()),
        "aggregate_id": str(uuid.uuid4()),
        "netsuite_id": "200",
        "operation": "UPSERT",
        "payload_hash": "c" * 64,
        "payload": {"netsuite_id": "200", "display_name": "Bad Co", "email": "bad@example.com"},
    }

    captured_payloads = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_payloads.append(body)
        return httpx.Response(
            200,
            headers={"X-API-CREDITS-REMAINING": "49990"},
            json={
                "data": [
                    {"code": "SUCCESS", "details": {"id": "zoho_100"}},
                    {"code": "INVALID_DATA", "message": "Invalid field value"},
                ]
            },
        )

    settings = Settings(migration_env="development", zoho_crm_external_id_field="Internal_ID")
    crm = ZohoCRMClient(
        settings=settings,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        access_token="fake_tok",
    )
    worker = CRMSyncWorker(session_factory=SessionLocal, crm_client=crm, settings=settings)
    summary = worker.process_batch([ev_ok, ev_bad])

    assert summary == {"delivered": 1, "retrying": 0, "dead_letter": 1}
    assert captured_payloads[0]["trigger"] == []
    assert captured_payloads[0]["data"][0]["Email"] == "good@iahe.test"
    assert crm.last_credits_remaining == 49990

    with SessionLocal() as s:
        mapping = s.execute(select(EntityMapping)).scalar_one()
        assert mapping.crm_record_id == "zoho_100"
        dlq = s.execute(select(DlqEvent)).scalar_one()
        assert str(dlq.event_id) == ev_bad["event_id"]
        st_ok = s.get(CrmDeliveryStatus, uuid.UUID(ev_ok["event_id"]))
        assert st_ok.status == "DELIVERED"
