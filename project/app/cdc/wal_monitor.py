"""
Sprint 7: PostgreSQL WAL & Replication Slot Lag Monitor.
Prevents silent WAL accumulation and disk exhaustion if a CDC consumer stalls.
"""
from typing import Any
from sqlalchemy import text
from sqlalchemy.orm import Session


def check_replication_slot_lag(session: Session, slot_name: str = "crm_cdc_slot", max_lag_bytes: int = 1_073_741_824) -> dict[str, Any]:
    """
    Query pg_replication_slots and compute retained WAL bytes.
    Returns status 'OK', 'WARNING', or 'MISSING'.
    """
    row = session.execute(
        text(
            """
            SELECT
                slot_name,
                active,
                pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn) AS retained_bytes
            FROM pg_replication_slots
            WHERE slot_name = :slot_name
            """
        ),
        {"slot_name": slot_name},
    ).mappings().fetchone()

    if not row:
        return {"slot_name": slot_name, "status": "MISSING", "active": False, "retained_bytes": 0}

    retained = int(row["retained_bytes"] or 0)
    status = "OK" if (row["active"] and retained < max_lag_bytes) else "WARNING"
    return {
        "slot_name": row["slot_name"],
        "status": status,
        "active": bool(row["active"]),
        "retained_bytes": retained,
    }
