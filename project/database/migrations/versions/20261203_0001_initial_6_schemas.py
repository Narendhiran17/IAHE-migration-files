"""Initial 6-schema PostgreSQL platform, pilot Customer tables, CDC publication, and roles.

Revision ID: 0001_initial_6_schemas
Revises:
Create Date: 2026-12-03
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_6_schemas"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMAS = ("netsuite_raw", "staging", "core", "integration", "cdc", "audit")


def upgrade() -> None:
    for schema in SCHEMAS:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    # 1. netsuite_raw.raw_records
    op.create_table(
        "raw_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("source_system", sa.String(length=32), nullable=False, server_default="netsuite"),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("netsuite_id", sa.String(length=64), nullable=False),
        sa.Column("netsuite_last_modified", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("payload_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("extracted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_system", "entity_type", "netsuite_id", name="uq_raw_source_entity_id"),
        schema="netsuite_raw",
    )
    op.create_index("idx_raw_entity_lmd", "raw_records", ["entity_type", "netsuite_last_modified"], schema="netsuite_raw")

    # 2. staging.stg_customers
    op.create_table(
        "stg_customers",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("netsuite_id", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=128), nullable=True),
        sa.Column("company_name", sa.String(length=255), nullable=True),
        sa.Column("first_name", sa.String(length=128), nullable=True),
        sa.Column("last_name", sa.String(length=128), nullable=True),
        sa.Column("alt_name", sa.String(length=255), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=64), nullable=True),
        sa.Column("mobile_phone", sa.String(length=64), nullable=True),
        sa.Column("is_person", sa.Boolean(), nullable=True),
        sa.Column("is_inactive", sa.Boolean(), nullable=True),
        sa.Column("entity_status", sa.String(length=64), nullable=True),
        sa.Column("currency_code", sa.CHAR(length=3), nullable=True),
        sa.Column("balance", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("overdue_balance", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("addresses_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("validation_status", sa.String(length=20), nullable=False, server_default="VALID"),
        sa.Column("validation_errors", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("source_last_modified", sa.DateTime(timezone=True), nullable=True),
        sa.Column("staged_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "netsuite_id", name="uq_stg_cust_run_ns"),
        schema="staging",
    )
    op.create_index("idx_stg_cust_status", "stg_customers", ["run_id", "validation_status"], schema="staging")

    # 3. core.customers & core.customer_addresses
    op.create_table(
        "customers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("netsuite_id", sa.String(length=64), nullable=False),
        sa.Column("netsuite_entity_id", sa.String(length=128), nullable=True),
        sa.Column("customer_type", sa.String(length=16), nullable=False, server_default="INDIVIDUAL"),
        sa.Column("company_name", sa.String(length=255), nullable=True),
        sa.Column("first_name", sa.String(length=128), nullable=True),
        sa.Column("last_name", sa.String(length=128), nullable=True),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=64), nullable=True),
        sa.Column("mobile_phone", sa.String(length=64), nullable=True),
        sa.Column("website", sa.String(length=255), nullable=True),
        sa.Column("currency_code", sa.CHAR(length=3), nullable=True),
        sa.Column("balance", sa.Numeric(precision=18, scale=4), nullable=False, server_default="0.0000"),
        sa.Column("overdue_balance", sa.Numeric(precision=18, scale=4), nullable=False, server_default="0.0000"),
        sa.Column("is_inactive", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("custom_attributes", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("payload_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("row_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("source_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("netsuite_id", name="uq_core_customers_ns_id"),
        schema="core",
    )
    op.create_index("idx_core_customers_entity_id", "customers", ["netsuite_entity_id"], schema="core")
    op.create_index("idx_core_customers_updated", "customers", ["updated_at"], schema="core")

    op.create_table(
        "customer_addresses",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("netsuite_address_id", sa.String(length=64), nullable=False),
        sa.Column("is_default_billing", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_default_shipping", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("addr1", sa.String(length=255), nullable=True),
        sa.Column("addr2", sa.String(length=255), nullable=True),
        sa.Column("city", sa.String(length=128), nullable=True),
        sa.Column("state", sa.String(length=64), nullable=True),
        sa.Column("zip", sa.String(length=32), nullable=True),
        sa.Column("country", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(["customer_id"], ["core.customers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id", "netsuite_address_id", name="uq_core_cust_addr"),
        schema="core",
    )

    # 4. integration tables
    op.create_table(
        "migration_runs",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_type", sa.String(length=32), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="RUNNING"),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("records_extracted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_loaded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reconciliation_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint("run_id"),
        schema="integration",
    )

    op.create_table(
        "sync_checkpoints",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_system", sa.String(length=32), nullable=False, server_default="netsuite"),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("checkpoint_type", sa.String(length=32), nullable=False),
        sa.Column("last_watermark_ts", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_source_id", sa.String(length=64), nullable=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_system", "entity_type", "checkpoint_type", name="uq_sync_checkpoint"),
        schema="integration",
    )

    op.create_table(
        "entity_mappings",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("netsuite_id", sa.String(length=64), nullable=False),
        sa.Column("core_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("crm_system", sa.String(length=32), nullable=False, server_default="zoho_crm"),
        sa.Column("crm_record_id", sa.String(length=128), nullable=True),
        sa.Column("last_synced_hash", sa.CHAR(length=64), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entity_type", "netsuite_id", "crm_system", name="uq_entity_mapping_ns_crm"),
        schema="integration",
    )
    op.create_index("idx_entity_mapping_core_id", "entity_mappings", ["core_id"], schema="integration")

    op.create_table(
        "crm_delivery_status",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("core_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_http_status", sa.Integer(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("event_id"),
        schema="integration",
    )
    op.create_index("idx_crm_delivery_state", "crm_delivery_status", ["status", "next_retry_at"], schema="integration")

    op.create_table(
        "dlq_events",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("core_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("error_category", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.String(length=128), nullable=True),
        sa.PrimaryKeyConstraint("event_id"),
        schema="integration",
    )
    op.create_index("idx_dlq_unresolved", "dlq_events", ["resolved_at", "entity_type"], schema="integration")

    # 5. cdc.outbox_events (Logical Replication Target)
    op.create_table(
        "outbox_events",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("aggregate_type", sa.String(length=64), nullable=False),
        sa.Column("aggregate_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("netsuite_id", sa.String(length=64), nullable=False),
        sa.Column("operation", sa.String(length=16), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("payload_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("event_id"),
        schema="cdc",
    )
    op.create_index("idx_outbox_created", "outbox_events", ["created_at"], schema="cdc")

    # 6. audit tables
    op.create_table(
        "error_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("source_record_id", sa.String(length=64), nullable=True),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("error_category", sa.String(length=32), nullable=False),
        sa.Column("error_detail", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="audit",
    )
    op.create_index("idx_audit_err_run", "error_logs", ["run_id", "stage"], schema="audit")

    op.create_table(
        "reconciliation_reports",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("source_count", sa.Integer(), nullable=False),
        sa.Column("raw_count", sa.Integer(), nullable=False),
        sa.Column("core_count", sa.Integer(), nullable=False),
        sa.Column("crm_delivered_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("discrepancy_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("financial_totals", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="audit",
    )

    # Logical Replication Publication on cdc.outbox_events ONLY
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'crm_cdc_pub') THEN
                CREATE PUBLICATION crm_cdc_pub FOR TABLE cdc.outbox_events;
            END IF;
        END
        $$;
        """
    )

    # Least-privilege role separation (idempotent creation; passwords set via env/ops)
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_worker') THEN
                CREATE ROLE app_worker NOLOGIN;
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cdc_replicator') THEN
                CREATE ROLE cdc_replicator NOLOGIN REPLICATION;
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_readonly') THEN
                CREATE ROLE app_readonly NOLOGIN;
            END IF;
        END
        $$;
        """
    )

    for schema in SCHEMAS:
        op.execute(f"GRANT USAGE ON SCHEMA {schema} TO app_worker, app_readonly")
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {schema} TO app_worker")
        op.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO app_worker")
        op.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {schema} TO app_readonly")

    op.execute("GRANT USAGE ON SCHEMA cdc TO cdc_replicator")
    op.execute("GRANT SELECT ON cdc.outbox_events TO cdc_replicator")


def downgrade() -> None:
    op.execute("DROP PUBLICATION IF EXISTS crm_cdc_pub")
    for schema in reversed(SCHEMAS):
        op.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
