"""
Sprint 9: Dead-Letter Queue (DLQ) Inspection and Manual Replay API Routes.
"""
from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.connectors.postgres.session import get_session_factory
from database.schemas.models import DlqEvent, OutboxEvent

router = APIRouter(prefix="/api/v1/dlq", tags=["dlq"])


@router.get("")
def list_unresolved_dlq(limit: int = 50):
    factory = get_session_factory()
    with factory() as session:
        rows = session.execute(
            select(DlqEvent).where(DlqEvent.resolved_at.is_(None)).limit(limit)
        ).scalars().all()
        return [
            {
                "event_id": str(r.event_id),
                "entity_type": r.entity_type,
                "core_id": str(r.core_id),
                "error_category": r.error_category,
                "error_message": r.error_message,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]


@router.post("/{event_id}/replay")
def replay_dlq_event(event_id: uuid.UUID, resolved_by: str = "operator"):
    factory = get_session_factory()
    with factory() as session:
        with session.begin():
            dlq = session.get(DlqEvent, event_id)
            if not dlq:
                raise HTTPException(status_code=404, detail="DLQ event not found")
            if dlq.resolved_at is not None:
                raise HTTPException(status_code=400, detail="DLQ event already resolved")

            new_event_id = uuid.uuid4()
            session.add(
                OutboxEvent(
                    event_id=new_event_id,
                    aggregate_type=dlq.entity_type,
                    aggregate_id=dlq.core_id,
                    netsuite_id=str(dlq.payload.get("netsuite_id") or ""),
                    operation="UPSERT",
                    payload=dlq.payload,
                    payload_hash=str(dlq.payload.get("payload_hash") or "0" * 64),
                )
            )
            dlq.resolved_at = datetime.now(timezone.utc)
            dlq.resolved_by = resolved_by
            return {"status": "requeued", "replayed_event_id": str(new_event_id)}
