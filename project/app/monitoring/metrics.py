"""
Sprint 10: Prometheus Metrics Definitions.
Keep high-cardinality IDs (source_record_id, event_id) in structured logs, never as metric labels.
"""
from prometheus_client import Counter, Gauge

MIGRATION_RECORDS_TOTAL = Counter(
    "integration_migration_records_total",
    "Total records processed by stage and outcome",
    ["entity_type", "stage", "outcome"],
)

CRM_DELIVERY_TOTAL = Counter(
    "integration_crm_delivery_total",
    "CRM delivery outcomes",
    ["entity_type", "crm_system", "status"],
)

WAL_LAG_BYTES = Gauge(
    "integration_pg_wal_lag_bytes",
    "PostgreSQL replication slot retained WAL bytes",
    ["slot_name"],
)

ZOHO_CREDITS_REMAINING = Gauge(
    "integration_zoho_credits_remaining",
    "Last reported Zoho CRM API credits remaining",
)
