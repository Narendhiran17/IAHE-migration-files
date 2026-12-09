"""
Sprint 6: NetSuite Incremental Synchronization Engine (Module C).
- Polls modified customers with an overlapping time window
- Suppresses no-op updates via payload_hash
- Polls DeletedRecord for parent customer deletions
- Advances MODIFIED_AT and DELETED_AT checkpoints strictly inside committed transactions
"""
from datetime import datetime, timezone
from typing import Any, Callable
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extraction.customer_extractor import CustomerExtractor
from app.migration.customer_initial_migrator import CustomerInitialMigrator
from app.transformation.customer_transformer import compute_payload_hash, parse_ns_datetime
from database.schemas.models import CoreCustomer, MigrationRun, OutboxEvent, SyncCheckpoint


class CustomerIncrementalSync:
    ENTITY_TYPE = "customer"
    MODIFIED_CP = "MODIFIED_AT"
    DELETED_CP = "DELETED_AT"

    def __init__(
        self,
        session_factory: Callable[[], Session],
        extractor: CustomerExtractor,
        default_watermark: datetime | None = None,
    ):
        self.session_factory = session_factory
        self.extractor = extractor
        self.default_watermark = default_watermark or datetime(2024, 1, 1, tzinfo=timezone.utc)
        self._migrator = CustomerInitialMigrator(session_factory=session_factory, extractor=extractor)

    def _get_watermark(self, session: Session, cp_type: str) -> datetime:
        cp = session.execute(
            select(SyncCheckpoint).where(
                SyncCheckpoint.source_system == "netsuite",
                SyncCheckpoint.entity_type == self.ENTITY_TYPE,
                SyncCheckpoint.checkpoint_type == cp_type,
            )
        ).scalar_one_or_none()
        if cp and cp.last_watermark_ts:
            ts = cp.last_watermark_ts
            return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        return self.default_watermark

    def _set_watermark(self, session: Session, cp_type: str, ts: datetime, run_id: uuid.UUID) -> None:
        cp = session.execute(
            select(SyncCheckpoint).where(
                SyncCheckpoint.source_system == "netsuite",
                SyncCheckpoint.entity_type == self.ENTITY_TYPE,
                SyncCheckpoint.checkpoint_type == cp_type,
            )
        ).scalar_one_or_none()
        if cp is None:
            session.add(
                SyncCheckpoint(
                    source_system="netsuite",
                    entity_type=self.ENTITY_TYPE,
                    checkpoint_type=cp_type,
                    last_watermark_ts=ts,
                    run_id=run_id,
                )
            )
        else:
            cp.last_watermark_ts = ts
            cp.run_id = run_id

    def run_incremental_cycle(self) -> dict[str, Any]:
        run_id = uuid.uuid4()
        with self.session_factory() as session:
            with session.begin():
                mod_wm = self._get_watermark(session, self.MODIFIED_CP)
                del_wm = self._get_watermark(session, self.DELETED_CP)
                session.add(
                    MigrationRun(
                        run_id=run_id,
                        run_type="INCREMENTAL",
                        entity_type=self.ENTITY_TYPE,
                        status="RUNNING",
                    )
                )

        total_extracted = 0
        total_loaded = 0
        total_unchanged = 0
        total_failed = 0
        total_deleted = 0
        newest_mod_ts = mod_wm
        newest_del_ts = del_wm

        try:
            for batch in self.extractor.extract_incremental(mod_wm):
                total_extracted += len(batch)
                with self.session_factory() as session:
                    with session.begin():
                        loaded, unchanged, failed = self._migrator._process_batch(session, batch, run_id)
                        total_loaded += loaded
                        total_unchanged += unchanged
                        total_failed += failed
                        for row in batch:
                            row_ts = parse_ns_datetime(row.get("lastmodifieddate"))
                            if row_ts and row_ts > newest_mod_ts:
                                newest_mod_ts = row_ts
                        if newest_mod_ts > mod_wm:
                            self._set_watermark(session, self.MODIFIED_CP, newest_mod_ts, run_id)

            for del_batch in self.extractor.extract_deleted_customers(del_wm):
                with self.session_factory() as session:
                    with session.begin():
                        for d in del_batch:
                            ns_id = str(d.get("recordid") or "")
                            del_ts = parse_ns_datetime(d.get("deleteddate")) or datetime.now(timezone.utc)
                            if del_ts > newest_del_ts:
                                newest_del_ts = del_ts
                            cust = session.execute(
                                select(CoreCustomer).where(CoreCustomer.netsuite_id == ns_id)
                            ).scalar_one_or_none()
                            if cust and not cust.is_deleted:
                                cust.is_deleted = True
                                cust.deleted_at = del_ts
                                cust.row_version += 1
                                total_deleted += 1
                                del_payload = {"netsuite_id": cust.netsuite_id, "is_deleted": True}
                                session.add(
                                    OutboxEvent(
                                        event_id=uuid.uuid4(),
                                        aggregate_type=self.ENTITY_TYPE,
                                        aggregate_id=cust.id,
                                        netsuite_id=cust.netsuite_id,
                                        operation="DELETE",
                                        payload=del_payload,
                                        payload_hash=compute_payload_hash(del_payload),
                                    )
                                )
                        if newest_del_ts > del_wm:
                            self._set_watermark(session, self.DELETED_CP, newest_del_ts, run_id)

            with self.session_factory() as session:
                with session.begin():
                    run_row = session.get(MigrationRun, run_id)
                    if run_row:
                        run_row.status = "COMPLETED"
                        run_row.completed_at = datetime.now(timezone.utc)
                        run_row.records_extracted = total_extracted
                        run_row.records_loaded = total_loaded
                        run_row.records_failed = total_failed
        except Exception:
            with self.session_factory() as session:
                with session.begin():
                    run_row = session.get(MigrationRun, run_id)
                    if run_row:
                        run_row.status = "FAILED"
                        run_row.completed_at = datetime.now(timezone.utc)
            raise

        return {
            "run_id": str(run_id),
            "records_extracted": total_extracted,
            "records_loaded": total_loaded,
            "records_unchanged": total_unchanged,
            "records_failed": total_failed,
            "records_deleted": total_deleted,
        }
