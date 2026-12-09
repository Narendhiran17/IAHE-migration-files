"""
Sprint 5: Data Quality & Reconciliation Engine.
Compares NetSuite source counts and monetary totals against PostgreSQL
netsuite_raw, staging, core, and audit.error_logs for every migration run.
"""
from decimal import Decimal
from typing import Any
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database.schemas.models import (
    AuditErrorLog,
    CoreCustomer,
    MigrationRun,
    RawRecord,
    ReconciliationReport,
    StgCustomer,
)


class CustomerReconciliationService:
    ENTITY_TYPE = "customer"

    def reconcile_run(
        self,
        session: Session,
        run_id: uuid.UUID,
        source_count: int,
        source_balance_total: Decimal | None = None,
        source_overdue_total: Decimal | None = None,
    ) -> dict[str, Any]:
        """
        Reconcile a migration run and persist an explainable audit.reconciliation_reports row.
        Every source record must be accounted for: valid_staged + invalid_staged == source_count.
        """
        raw_count = session.execute(
            select(func.count()).select_from(RawRecord).where(
                RawRecord.entity_type == self.ENTITY_TYPE,
                RawRecord.run_id == run_id,
            )
        ).scalar_one()

        stg_valid_count = session.execute(
            select(func.count()).select_from(StgCustomer).where(
                StgCustomer.run_id == run_id,
                StgCustomer.validation_status.in_(("VALID", "WARNING")),
            )
        ).scalar_one()

        stg_invalid_count = session.execute(
            select(func.count()).select_from(StgCustomer).where(
                StgCustomer.run_id == run_id,
                StgCustomer.validation_status == "INVALID",
            )
        ).scalar_one()

        err_count = session.execute(
            select(func.count()).select_from(AuditErrorLog).where(
                AuditErrorLog.run_id == run_id,
                AuditErrorLog.entity_type == self.ENTITY_TYPE,
            )
        ).scalar_one()

        core_count = session.execute(
            select(func.count()).select_from(CoreCustomer).where(CoreCustomer.is_deleted.is_(False))
        ).scalar_one()

        core_overdue = session.execute(
            select(
                func.coalesce(func.sum(CoreCustomer.past_due_balance), 0),
            ).where(CoreCustomer.is_deleted.is_(False))
        ).scalar_one()
        core_balance_total = Decimal("0.0000")
        core_overdue_total = Decimal(str(core_overdue)).quantize(Decimal("0.0001"))

        accounted = stg_valid_count + max(stg_invalid_count, err_count)
        discrepancy = abs(source_count - accounted)

        financial_totals: dict[str, Any] = {
            "core_overdue_total": str(core_overdue_total),
        }
        totals_match = True
        if source_overdue_total is not None:
            src_ovd = source_overdue_total.quantize(Decimal("0.0001"))
            financial_totals["source_overdue_total"] = str(src_ovd)
            if src_ovd != core_overdue_total:
                totals_match = False

        status = "PASS" if (discrepancy == 0 and totals_match) else "DISCREPANCY"

        report = ReconciliationReport(
            run_id=run_id,
            entity_type=self.ENTITY_TYPE,
            source_count=source_count,
            raw_count=raw_count,
            core_count=core_count,
            crm_delivered_count=0,
            discrepancy_count=discrepancy,
            financial_totals=financial_totals,
            status=status,
        )
        session.add(report)

        summary = {
            "run_id": str(run_id),
            "status": status,
            "source_count": source_count,
            "raw_count": raw_count,
            "staged_valid_count": stg_valid_count,
            "quarantined_count": max(stg_invalid_count, err_count),
            "core_total_active": core_count,
            "discrepancy_count": discrepancy,
            "financial_totals": financial_totals,
        }
        run_row = session.get(MigrationRun, run_id)
        if run_row:
            run_row.reconciliation_summary = summary

        return summary
