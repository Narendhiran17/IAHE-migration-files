"""
Integration tests for CustomerInitialMigrator using SQLAlchemy ORM in-memory DB:
- Verifies full ELT load (netsuite_raw -> staging -> core -> cdc.outbox_events)
- Verifies idempotent re-run suppresses duplicate outbox events
- Verifies invalid record isolation to audit.error_logs without aborting batch
- Verifies mid-run checkpoint resume (start_after_id)
"""
from sqlalchemy import BigInteger, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from app.connectors.postgres.session import Base
from app.extraction.customer_extractor import CustomerExtractor
from app.migration.customer_initial_migrator import CustomerInitialMigrator
from database.schemas.models import (
    AuditErrorLog,
    CoreCustomer,
    MigrationRun,
    OutboxEvent,
    RawRecord,
    SyncCheckpoint,
)


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(type_, compiler, **kw):
    return "CHAR(36)"


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(type_, compiler, **kw):
    return "INTEGER"


class FakeBackend:
    def __init__(self, rows: list[dict]):
        self.rows = rows

    def iter_pages(self, query: str, limit: int = 1000):
        after_id = 0
        if "WHERE id > " in query:
            after_id = int(query.split("WHERE id > ")[1].split(" ")[0])
        filtered = [r for r in self.rows if int(r["id"]) > after_id]
        if filtered:
            yield filtered


def _make_session_factory():
    engine = create_engine(
        "sqlite:///:memory:",
        execution_options={
            "schema_translate_map": {
                "netsuite_raw": None,
                "staging": None,
                "core": None,
                "integration": None,
                "cdc": None,
                "audit": None,
            }
        },
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


def test_initial_migrator_loads_quarantines_and_is_idempotent():
    SessionLocal = _make_session_factory()
    rows = [
        {"id": 10, "entityid": "C10", "firstname": "Alice", "lastname": "Smith", "isperson": "T", "balance": "50.00"},
        {"id": 20, "entityid": "C20", "firstname": "Bad", "lastname": "Decimal", "balance": "BAD_NUM"},
        {"id": 30, "entityid": "C30", "companyname": "Acme Corp", "isperson": "F", "balance": "100.25"},
    ]
    extractor = CustomerExtractor(backend=FakeBackend(rows))
    migrator = CustomerInitialMigrator(session_factory=SessionLocal, extractor=extractor)

    res1 = migrator.run()
    assert res1["records_extracted"] == 3
    assert res1["records_loaded"] == 2
    assert res1["records_failed"] == 1

    with SessionLocal() as s:
        assert len(s.execute(select(RawRecord)).scalars().all()) == 2
        assert len(s.execute(select(CoreCustomer)).scalars().all()) == 2
        assert len(s.execute(select(OutboxEvent)).scalars().all()) == 2
        assert len(s.execute(select(AuditErrorLog)).scalars().all()) == 1
        cp = s.execute(select(SyncCheckpoint)).scalar_one()
        assert cp.last_source_id == "30"
        run = s.execute(select(MigrationRun)).scalar_one()
        assert run.status == "COMPLETED"

    # Reset checkpoint to 0 to simulate re-running same records -> 0 new outbox events
    with SessionLocal() as s:
        with s.begin():
            cp = s.execute(select(SyncCheckpoint)).scalar_one()
            cp.last_source_id = "0"

    res2 = migrator.run()
    assert res2["records_unchanged"] == 2
    assert res2["records_loaded"] == 0
    with SessionLocal() as s:
        assert len(s.execute(select(OutboxEvent)).scalars().all()) == 2


def test_initial_migrator_resumes_from_checkpoint():
    SessionLocal = _make_session_factory()
    with SessionLocal() as s:
        with s.begin():
            s.add(
                SyncCheckpoint(
                    source_system="netsuite",
                    entity_type="customer",
                    checkpoint_type="KEYSET_ID",
                    last_source_id="10",
                )
            )

    rows = [
        {"id": 10, "entityid": "C10", "firstname": "Already", "lastname": "Done"},
        {"id": 25, "entityid": "C25", "firstname": "Next", "lastname": "Customer"},
    ]
    migrator = CustomerInitialMigrator(
        session_factory=SessionLocal,
        extractor=CustomerExtractor(backend=FakeBackend(rows)),
    )
    res = migrator.run()
    assert res["resumed_after_id"] == 10
    assert res["records_extracted"] == 1
    assert res["records_loaded"] == 1
