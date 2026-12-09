"""
Initial Migration Engine for Pilot Entity: Customers (Module B).
Executes resumable, batched ELT:
  NetSuite -> netsuite_raw.raw_records -> staging.stg_customers
           -> core.customers + core.customer_addresses -> cdc.outbox_events
Checkpoints advance strictly inside the same ACID transaction as the loaded batch.
"""
from datetime import datetime, timezone
import json
from typing import Any, Callable
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extraction.customer_extractor import CustomerExtractor
from app.transformation.customer_transformer import compute_payload_hash, normalize_customer_record
from app.validation.customer_validator import validate_normalized_customer
from database.schemas.models import (
    AuditErrorLog,
    CoreCustomer,
    CoreCustomerAddress,
    MigrationRun,
    OutboxEvent,
    RawRecord,
    StgCustomer,
    SyncCheckpoint,
)


class CustomerInitialMigrator:
    ENTITY_TYPE = "customer"
    CHECKPOINT_TYPE = "KEYSET_ID"

    def __init__(self, session_factory: Callable[[], Session], extractor: CustomerExtractor):
        self.session_factory = session_factory
        self.extractor = extractor

    def _get_resume_id(self, session: Session) -> int:
        cp = session.execute(
            select(SyncCheckpoint).where(
                SyncCheckpoint.source_system == "netsuite",
                SyncCheckpoint.entity_type == self.ENTITY_TYPE,
                SyncCheckpoint.checkpoint_type == self.CHECKPOINT_TYPE,
            )
        ).scalar_one_or_none()
        if cp and cp.last_source_id and cp.last_source_id.isdigit():
            return int(cp.last_source_id)
        return 0

    def _upsert_checkpoint(self, session: Session, last_id: int, run_id: uuid.UUID) -> None:
        cp = session.execute(
            select(SyncCheckpoint).where(
                SyncCheckpoint.source_system == "netsuite",
                SyncCheckpoint.entity_type == self.ENTITY_TYPE,
                SyncCheckpoint.checkpoint_type == self.CHECKPOINT_TYPE,
            )
        ).scalar_one_or_none()
        if cp is None:
            cp = SyncCheckpoint(
                source_system="netsuite",
                entity_type=self.ENTITY_TYPE,
                checkpoint_type=self.CHECKPOINT_TYPE,
                last_source_id=str(last_id),
                run_id=run_id,
            )
            session.add(cp)
        else:
            cp.last_source_id = str(last_id)
            cp.run_id = run_id

    def _upsert_raw(self, session: Session, raw: dict[str, Any], run_id: uuid.UUID, lmd: datetime | None) -> None:
        ns_id = str(raw["id"])
        safe_raw = json.loads(json.dumps(raw, default=str))
        raw_hash = compute_payload_hash(safe_raw)
        existing = session.execute(
            select(RawRecord).where(
                RawRecord.source_system == "netsuite",
                RawRecord.entity_type == self.ENTITY_TYPE,
                RawRecord.netsuite_id == ns_id,
            )
        ).scalar_one_or_none()
        if existing is None:
            session.add(
                RawRecord(
                    source_system="netsuite",
                    entity_type=self.ENTITY_TYPE,
                    netsuite_id=ns_id,
                    netsuite_last_modified=lmd,
                    raw_payload=safe_raw,
                    payload_hash=raw_hash,
                    run_id=run_id,
                )
            )
        else:
            existing.raw_payload = safe_raw
            existing.payload_hash = raw_hash
            existing.netsuite_last_modified = lmd
            existing.run_id = run_id

    def _sync_addresses(self, session: Session, customer: CoreCustomer, addresses: list[dict[str, Any]]) -> None:
        existing_map = {a.netsuite_address_id: a for a in customer.addresses}
        seen_ids: set[str] = set()
        for addr in addresses:
            addr_id = addr["netsuite_address_id"]
            if not addr_id:
                continue
            seen_ids.add(addr_id)
            target = existing_map.get(addr_id)
            if target is None:
                customer.addresses.append(CoreCustomerAddress(customer_id=customer.id, **addr))
            else:
                for field, val in addr.items():
                    setattr(target, field, val)
        for addr_id, existing_addr in list(existing_map.items()):
            if addr_id not in seen_ids:
                customer.addresses.remove(existing_addr)
        session.flush()
        customer.default_billing_address_id = next(
            (a.id for a in customer.addresses if a.is_default_billing), None
        )
        customer.default_shipping_address_id = next(
            (a.id for a in customer.addresses if a.is_default_shipping), None
        )

    def _process_batch(self, session: Session, batch: list[dict[str, Any]], run_id: uuid.UUID) -> tuple[int, int, int]:
        """Process one batch atomically. Returns (loaded_count, skipped_unchanged, failed_count)."""
        loaded = 0
        unchanged = 0
        failed = 0
        max_id = 0

        for raw in batch:
            ns_id_raw = raw.get("id")
            if ns_id_raw is not None and str(ns_id_raw).isdigit():
                max_id = max(max_id, int(ns_id_raw))

            try:
                norm = normalize_customer_record(raw)
                is_valid, status, issues = validate_normalized_customer(norm)
            except Exception as exc:
                failed += 1
                session.add(
                    AuditErrorLog(
                        run_id=run_id,
                        entity_type=self.ENTITY_TYPE,
                        source_record_id=str(ns_id_raw) if ns_id_raw is not None else None,
                        stage="TRANSFORM",
                        error_category="VALIDATION",
                        error_detail={"error": str(exc)},
                    )
                )
                continue

            self._upsert_raw(session, raw, run_id, norm["source_updated_at"])

            session.add(
                StgCustomer(
                    run_id=run_id,
                    netsuite_id=norm["netsuite_id"],
                    entity_id=norm["netsuite_entity_id"],
                    company_name=norm["company_name"],
                    first_name=norm["first_name"],
                    last_name=norm["last_name"],
                    alt_name=norm["alt_name"],
                    email=norm["email"],
                    phone=norm["phone"],
                    mobile_phone=norm["mobile_phone"],
                    is_person=norm["is_person"],
                    is_inactive=norm["is_inactive"],
                    entity_status=norm["entity_status"],
                    currency_code=norm["currency_code"],
                    balance=norm["balance"],
                    overdue_balance=norm["overdue_balance"],
                    addresses_json=norm["addresses"],
                    validation_status=status,
                    validation_errors=issues or None,
                    source_last_modified=norm["source_updated_at"],
                )
            )

            if not is_valid:
                failed += 1
                session.add(
                    AuditErrorLog(
                        run_id=run_id,
                        entity_type=self.ENTITY_TYPE,
                        source_record_id=norm["netsuite_id"],
                        stage="TRANSFORM",
                        error_category="VALIDATION",
                        error_detail={"issues": issues},
                    )
                )
                continue

            core_cust = session.execute(
                select(CoreCustomer).where(CoreCustomer.netsuite_id == norm["netsuite_id"])
            ).scalar_one_or_none()

            if core_cust is None:
                core_cust = CoreCustomer(
                    id=uuid.uuid4(),
                    netsuite_id=norm["netsuite_id"],
                    netsuite_entity_id=norm["netsuite_entity_id"],
                    external_id=norm["external_id"],
                    customer_type=norm["customer_type"],
                    is_person=norm["is_person"],
                    salutation=norm["salutation"],
                    company_name=norm["company_name"],
                    first_name=norm["first_name"],
                    middle_name=norm["middle_name"],
                    last_name=norm["last_name"],
                    alt_name=norm["alt_name"],
                    display_name=norm["display_name"],
                    nickname=norm["nickname"],
                    professional_title=norm["professional_title"],
                    title=norm["title"],
                    ui_id_number=norm["ui_id_number"],
                    license_notes=norm["license_notes"],
                    email=norm["email"],
                    alt_email=norm["alt_email"],
                    bad_email_address=norm["bad_email_address"],
                    unsubscribed_email=norm["unsubscribed_email"],
                    phone=norm["phone"],
                    mobile_phone=norm["mobile_phone"],
                    home_phone=norm["home_phone"],
                    alt_phone=norm["alt_phone"],
                    fax=norm["fax"],
                    website=norm["website"],
                    url=norm["url"],
                    stage=norm["stage"],
                    graduation_date=norm["graduation_date"],
                    bad_address=norm["bad_address"],
                    no_postal_promotions=norm["no_postal_promotions"],
                    iahp_expiry_date=norm["iahp_expiry_date"],
                    iahp_auto_renew=norm["iahp_auto_renew"],
                    name_source=norm["name_source"],
                    curriculum_removal=norm["curriculum_removal"],
                    seminar_location_preference=norm["seminar_location_preference"],
                    past_due_balance=norm["past_due_balance"],
                    comments=norm["comments"],
                    is_inactive=norm["is_inactive"],
                    payload_hash=norm["payload_hash"],
                    row_version=1,
                    source_created_at=norm["source_created_at"],
                    source_updated_at=norm["source_updated_at"],
                )
                session.add(core_cust)
                session.flush()
                self._sync_addresses(session, core_cust, norm["addresses"])
                emit_outbox = True
            elif core_cust.payload_hash != norm["payload_hash"]:
                for field in (
                    "netsuite_entity_id", "external_id", "customer_type", "is_person",
                    "salutation", "company_name", "first_name", "middle_name", "last_name",
                    "alt_name", "display_name", "nickname", "professional_title", "title",
                    "ui_id_number", "license_notes", "email", "alt_email", "bad_email_address",
                    "unsubscribed_email", "phone", "mobile_phone", "home_phone", "alt_phone",
                    "fax", "website", "url", "stage", "graduation_date",
                    "bad_address", "no_postal_promotions", "iahp_expiry_date", "iahp_auto_renew",
                    "name_source", "curriculum_removal", "seminar_location_preference",
                    "past_due_balance", "comments", "is_inactive", "payload_hash",
                    "source_updated_at",
                ):
                    setattr(core_cust, field, norm[field])
                core_cust.row_version += 1
                self._sync_addresses(session, core_cust, norm["addresses"])
                emit_outbox = True
            else:
                unchanged += 1
                emit_outbox = False

            if emit_outbox:
                loaded += 1
                session.add(
                    OutboxEvent(
                        event_id=uuid.uuid4(),
                        aggregate_type=self.ENTITY_TYPE,
                        aggregate_id=core_cust.id,
                        netsuite_id=core_cust.netsuite_id,
                        operation="UPSERT",
                        payload={
                            "netsuite_id": core_cust.netsuite_id,
                            "netsuite_entity_id": core_cust.netsuite_entity_id,
                            "display_name": core_cust.display_name,
                            "customer_type": core_cust.customer_type,
                            "email": core_cust.email,
                            "phone": core_cust.phone,
                            "is_inactive": core_cust.is_inactive,
                            "addresses": norm["addresses"],
                        },
                        payload_hash=norm["payload_hash"],
                    )
                )

        if max_id > 0:
            self._upsert_checkpoint(session, max_id, run_id)

        return loaded, unchanged, failed

    def run(self, chunk_size: int = 50_000) -> dict[str, Any]:
        run_id = uuid.uuid4()
        with self.session_factory() as session:
            with session.begin():
                start_after_id = self._get_resume_id(session)
                session.add(
                    MigrationRun(
                        run_id=run_id,
                        run_type="INITIAL",
                        entity_type=self.ENTITY_TYPE,
                        status="RUNNING",
                    )
                )

        total_extracted = 0
        total_loaded = 0
        total_unchanged = 0
        total_failed = 0

        try:
            for batch in self.extractor.extract_full_keyset(start_after_id=start_after_id, chunk_size=chunk_size):
                total_extracted += len(batch)
                with self.session_factory() as session:
                    with session.begin():
                        loaded, unchanged, failed = self._process_batch(session, batch, run_id)
                        total_loaded += loaded
                        total_unchanged += unchanged
                        total_failed += failed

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
                        run_row.records_extracted = total_extracted
                        run_row.records_loaded = total_loaded
                        run_row.records_failed = total_failed
            raise

        return {
            "run_id": str(run_id),
            "resumed_after_id": start_after_id,
            "records_extracted": total_extracted,
            "records_loaded": total_loaded,
            "records_unchanged": total_unchanged,
            "records_failed": total_failed,
        }
