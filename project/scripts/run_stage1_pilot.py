"""
Stage 1 Live Pilot Script:
1. Extracts strictly 1 Customer from live NetSuite ODBC (read-only).
2. Loads into live PostgreSQL (netsuite_raw -> staging -> core -> cdc.outbox_events).
3. Runs CustomerReconciliationService.
4. Verifies Debezium Server streams the outbox event to Redis Streams.
"""
import time
import uuid
from decimal import Decimal

import redis

from app.config.settings import get_settings
from app.connectors.netsuite.odbc_client import NetSuiteODBCClient
from app.connectors.postgres.session import get_session_factory
from app.extraction.customer_extractor import CUSTOMER_COLUMNS, CustomerExtractor
from app.migration.customer_initial_migrator import CustomerInitialMigrator
from app.validation.reconciliation import CustomerReconciliationService
from database.schemas.models import MigrationRun


def main() -> None:
    settings = get_settings()
    SessionLocal = get_session_factory()

    cols = ", ".join(CUSTOMER_COLUMNS)
    with NetSuiteODBCClient(settings=settings) as ns:
        rows = ns.execute_query(f"SELECT TOP 1 {cols} FROM customer ORDER BY id ASC")

    print(f"[1/4] Extracted from NetSuite ODBC: {len(rows)} row(s) | NS ID: {rows[0]['id']}")

    run_id = uuid.uuid4()
    migrator = CustomerInitialMigrator(SessionLocal, CustomerExtractor(backend=None))
    with SessionLocal() as s:
        with s.begin():
            s.add(MigrationRun(run_id=run_id, run_type="PILOT_1", entity_type="customer", status="RUNNING"))
            loaded, unchanged, failed = migrator._process_batch(s, rows, run_id)
            run_row = s.get(MigrationRun, run_id)
            run_row.status = "COMPLETED"
            run_row.records_extracted = len(rows)
            run_row.records_loaded = loaded
            run_row.records_failed = failed

            bal = Decimal(str(rows[0].get("balancesearch") or 0))
            ovd = Decimal(str(rows[0].get("overduebalancesearch") or 0))
            recon = CustomerReconciliationService().reconcile_run(
                s,
                run_id=run_id,
                source_count=len(rows),
                source_balance_total=bal,
                source_overdue_total=ovd,
            )

    print(f"[2/4] PostgreSQL Load -> loaded={loaded}, unchanged={unchanged}, failed={failed}")
    print(f"[3/4] Reconciliation  -> status={recon['status']}, discrepancy={recon['discrepancy_count']}")

    time.sleep(3)
    r = redis.from_url(settings.redis_celery_url)
    keys = r.keys("*outbox_events*")
    print(f"[4/4] Redis CDC Keys  -> {[k.decode() for k in keys]}")
    for k in keys:
        entries = r.xrange(k, "-", "+", count=5)
        print(f"      Stream {k.decode()}: {len(entries)} event(s)")


if __name__ == "__main__":
    main()
