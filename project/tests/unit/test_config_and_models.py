"""
Unit tests for Sprint 2: Settings, 6-Schema ORM Metadata, Constraints, and FastAPI Liveness.
"""
from app.config.settings import Settings
from app.connectors.postgres.session import Base
import database.schemas.models  # noqa: F401


def test_settings_builds_urls_without_hardcoded_secrets():
    s = Settings(
        postgres_user="app_migrator",
        postgres_password="pw",
        postgres_worker_user="app_worker",
        postgres_worker_password="wpw",
        postgres_host="db.internal",
        postgres_port=5432,
        postgres_db="integration_db",
        redis_host="redis.internal",
        redis_port=6379,
    )
    assert "app_migrator:pw@db.internal:5432/integration_db" in s.database_url
    assert "app_worker:wpw@db.internal:5432/integration_db" in s.worker_database_url
    assert s.redis_celery_url == "redis://redis.internal:6379/0"


def test_all_six_schemas_registered_in_metadata():
    schemas = {table.schema for table in Base.metadata.tables.values()}
    assert schemas == {"netsuite_raw", "staging", "core", "integration", "cdc", "audit"}


def test_core_customers_uses_immutable_netsuite_id_unique_constraint():
    customers = Base.metadata.tables["core.customers"]
    unique_cols = [
        tuple(c.name for c in uc.columns)
        for uc in customers.constraints
        if uc.__class__.__name__ == "UniqueConstraint"
    ]
    assert ("netsuite_id",) in unique_cols
    assert ("email",) not in unique_cols
