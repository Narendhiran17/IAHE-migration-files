"""
Sprint 8 & 9: CRM Synchronization Worker (Module G).
Consumes outbox events in micro-batches (<= 100), maps to Zoho CRM Accounts,
tracks per-event delivery status & entity_mappings, and routes failures to DLQ.
"""
from datetime import datetime, timezone
from typing import Any, Callable
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import Settings, get_settings
from app.connectors.crm.zoho_crm_client import ZohoCRMClient
from app.retry.error_classifier import ErrorCategory, classify_http_error, compute_next_retry_at
from app.security.email_guard import EmailGuard
from database.schemas.models import (
    AuditErrorLog,
    CrmDeliveryStatus,
    DlqEvent,
    EntityMapping,
)


def map_customer_event_to_zoho_account(event: dict[str, Any], settings: Settings) -> dict[str, Any]:
    """Map an outbox event payload to a Zoho CRM Accounts record."""
    p = event["payload"]
    ns_id = str(event["netsuite_id"])
    ext_field = settings.zoho_crm_external_id_field

    if event.get("operation") == "DELETE":
        return {
            ext_field: ns_id,
            "Account_Name": f"DELETED - {ns_id}",
            "Description": "Deactivated/Deleted in NetSuite ERP",
        }

    safe_email = EmailGuard.sanitize_email(
        p.get("email"),
        entity_id=p.get("netsuite_entity_id") or ns_id,
        migration_env=settings.migration_env,
    )
    record: dict[str, Any] = {
        ext_field: ns_id,
        "Account_Name": p.get("display_name") or f"Customer-{ns_id}",
        "Email": safe_email,
        "Phone": p.get("phone") or "555-0100",
        "Type": "Individual" if p.get("customer_type") == "INDIVIDUAL" else "Company",
    }
    if p.get("netsuite_entity_id"):
        record["Net_Suite_ID"] = str(p["netsuite_entity_id"])

    addresses = p.get("addresses") or []
    billing = next((a for a in addresses if a.get("is_default_billing")), addresses[0] if addresses else None)
    if billing:
        record["Billing_Street"] = billing.get("addr1") or ""
        record["Billing_City"] = billing.get("city") or ""
        record["Billing_State"] = billing.get("state") or ""
        record["Billing_Code"] = billing.get("zip") or ""
        record["Billing_Country"] = billing.get("country") or ""
    return record


class CRMSyncWorker:
    ENTITY_TYPE = "customer"
    CRM_SYSTEM = "zoho_crm"
    CRM_MODULE = "Accounts"

    def __init__(
        self,
        session_factory: Callable[[], Session],
        crm_client: ZohoCRMClient,
        settings: Settings | None = None,
        max_attempts: int = 5,
    ):
        self.session_factory = session_factory
        self.crm_client = crm_client
        self.settings = settings or get_settings()
        self.max_attempts = max_attempts

    def _record_dlq(
        self,
        session: Session,
        event_id: uuid.UUID,
        core_id: uuid.UUID,
        payload: dict[str, Any],
        category: ErrorCategory,
        message: str,
        http_status: int | None,
    ) -> None:
        status_row = session.get(CrmDeliveryStatus, event_id)
        if status_row is None:
            status_row = CrmDeliveryStatus(
                event_id=event_id,
                entity_type=self.ENTITY_TYPE,
                core_id=core_id,
                status="DEAD_LETTER",
                attempt_count=1,
                last_http_status=http_status,
                last_error=message,
            )
            session.add(status_row)
        else:
            status_row.status = "DEAD_LETTER"
            status_row.last_http_status = http_status
            status_row.last_error = message

        if session.get(DlqEvent, event_id) is None:
            session.add(
                DlqEvent(
                    event_id=event_id,
                    entity_type=self.ENTITY_TYPE,
                    core_id=core_id,
                    payload=payload,
                    error_category=category.value,
                    error_message=message,
                )
            )
        session.add(
            AuditErrorLog(
                entity_type=self.ENTITY_TYPE,
                event_id=event_id,
                stage="CRM_SYNC",
                error_category=category.value,
                error_detail={"http_status": http_status, "message": message},
            )
        )

    def process_batch(self, events: list[dict[str, Any]]) -> dict[str, int]:
        if not events:
            return {"delivered": 0, "retrying": 0, "dead_letter": 0}

        delivered = 0
        retrying = 0
        dead_letter = 0

        for i in range(0, len(events), ZohoCRMClient.MAX_BATCH_SIZE):
            chunk = events[i : i + ZohoCRMClient.MAX_BATCH_SIZE]
            zoho_records = [map_customer_event_to_zoho_account(ev, self.settings) for ev in chunk]

            http_status: int | None = None
            res_body: dict[str, Any] = {}
            exc_msg: str | None = None

            try:
                res = self.crm_client.upsert_records(self.CRM_MODULE, zoho_records)
                http_status = res.status_code
                try:
                    res_body = res.json()
                except Exception:
                    res_body = {"raw": res.text[:500]}
            except Exception as exc:
                exc_msg = str(exc)

            with self.session_factory() as session:
                with session.begin():
                    if http_status in (200, 201) and isinstance(res_body.get("data"), list):
                        for ev, item_res in zip(chunk, res_body["data"]):
                            ev_id = uuid.UUID(str(ev["event_id"]))
                            core_id = uuid.UUID(str(ev["aggregate_id"]))
                            ns_id = str(ev["netsuite_id"])
                            ok = item_res.get("code") == "SUCCESS" or item_res.get("status") == "success"

                            if ok:
                                delivered += 1
                                crm_id = str((item_res.get("details") or {}).get("id") or "")
                                st = session.get(CrmDeliveryStatus, ev_id) or CrmDeliveryStatus(
                                    event_id=ev_id, entity_type=self.ENTITY_TYPE, core_id=core_id, attempt_count=0
                                )
                                st.status = "DELIVERED"
                                st.attempt_count = (st.attempt_count or 0) + 1
                                st.last_http_status = http_status
                                st.last_error = None
                                session.merge(st)

                                mapping = session.execute(
                                    select(EntityMapping).where(
                                        EntityMapping.entity_type == self.ENTITY_TYPE,
                                        EntityMapping.netsuite_id == ns_id,
                                        EntityMapping.crm_system == self.CRM_SYSTEM,
                                    )
                                ).scalar_one_or_none()
                                if mapping is None:
                                    session.add(
                                        EntityMapping(
                                            entity_type=self.ENTITY_TYPE,
                                            netsuite_id=ns_id,
                                            core_id=core_id,
                                            crm_system=self.CRM_SYSTEM,
                                            crm_record_id=crm_id or None,
                                            last_synced_hash=ev.get("payload_hash"),
                                            last_synced_at=datetime.now(timezone.utc),
                                        )
                                    )
                                else:
                                    mapping.crm_record_id = crm_id or mapping.crm_record_id
                                    mapping.last_synced_hash = ev.get("payload_hash")
                                    mapping.last_synced_at = datetime.now(timezone.utc)
                            else:
                                dead_letter += 1
                                self._record_dlq(
                                    session,
                                    ev_id,
                                    core_id,
                                    ev["payload"],
                                    ErrorCategory.PERMANENT_VALIDATION,
                                    str(item_res.get("message") or item_res),
                                    http_status,
                                )
                    else:
                        cat = classify_http_error(http_status)
                        err_text = exc_msg or str(res_body)[:500]
                        for ev in chunk:
                            ev_id = uuid.UUID(str(ev["event_id"]))
                            core_id = uuid.UUID(str(ev["aggregate_id"]))
                            st = session.get(CrmDeliveryStatus, ev_id)
                            attempts = (st.attempt_count if st else 0) + 1
                            if cat == ErrorCategory.PERMANENT_VALIDATION or attempts >= self.max_attempts:
                                dead_letter += 1
                                self._record_dlq(session, ev_id, core_id, ev["payload"], cat, err_text, http_status)
                            else:
                                retrying += 1
                                if st is None:
                                    st = CrmDeliveryStatus(
                                        event_id=ev_id,
                                        entity_type=self.ENTITY_TYPE,
                                        core_id=core_id,
                                    )
                                    session.add(st)
                                st.status = "RETRYING"
                                st.attempt_count = attempts
                                st.next_retry_at = compute_next_retry_at(attempts)
                                st.last_http_status = http_status
                                st.last_error = err_text

        return {"delivered": delivered, "retrying": retrying, "dead_letter": dead_letter}
