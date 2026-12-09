"""
Application Configuration using Pydantic Settings.
Loads configuration from environment variables and .env without hardcoding secrets.
"""
from functools import lru_cache
from urllib.parse import quote_plus
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Environment
    migration_env: str = Field(default="development")
    app_name: str = Field(default="netsuite-pg-crm-platform")
    log_level: str = Field(default="INFO")

    # PostgreSQL
    postgres_host: str = Field(default="localhost")
    postgres_port: int = Field(default=5432)
    postgres_db: str = Field(default="integration_db")
    postgres_voided_db: str = Field(default="integration_voided_db")
    postgres_user: str = Field(default="app_migrator")
    postgres_password: str = Field(default="")
    postgres_worker_user: str = Field(default="app_worker")
    postgres_worker_password: str = Field(default="")
    postgres_cdc_user: str = Field(default="cdc_replicator")
    postgres_cdc_password: str = Field(default="")
    postgres_readonly_user: str = Field(default="app_readonly")
    postgres_readonly_password: str = Field(default="")
    postgres_sslmode: str = Field(default="prefer")

    # Redis
    redis_host: str = Field(default="localhost")
    redis_port: int = Field(default=6379)
    redis_password: str = Field(default="")
    redis_db_celery: int = Field(default=0)
    redis_db_results: int = Field(default=1)
    redis_cdc_stream_key: str = Field(default="pg-cdc.cdc.outbox_events")

    # NetSuite
    netsuite_account_id: str = Field(default="")
    netsuite_role_id: int = Field(default=57)
    netsuite_host: str = Field(default="")
    netsuite_port: int = Field(default=1708)
    netsuite_data_source: str = Field(default="NetSuite2.com")
    netsuite_consumer_key: str = Field(default="")
    netsuite_consumer_secret: str = Field(default="")
    netsuite_token_id: str = Field(default="")
    netsuite_token_secret: str = Field(default="")

    # Zoho CRM
    zoho_client_id: str = Field(default="")
    zoho_client_secret: str = Field(default="")
    zoho_refresh_token: str = Field(default="")
    zoho_api_domain: str = Field(default="https://www.zohoapis.com")
    zoho_accounts_url: str = Field(default="https://accounts.zoho.com")
    zoho_crm_external_id_field: str = Field(default="Internal_ID")
    zoho_books_org_id: str = Field(default="")

    @property
    def database_url(self) -> str:
        """Primary SQLAlchemy URL (migrator role for Alembic / admin)."""
        user = quote_plus(self.postgres_user)
        pwd = quote_plus(self.postgres_password)
        return (
            f"postgresql+psycopg://{user}:{pwd}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
            f"?sslmode={self.postgres_sslmode}"
        )

    @property
    def voided_database_url(self) -> str:
        """SQLAlchemy URL for the voided/inactive records database."""
        user = quote_plus(self.postgres_user)
        pwd = quote_plus(self.postgres_password)
        return (
            f"postgresql+psycopg://{user}:{pwd}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_voided_db}"
            f"?sslmode={self.postgres_sslmode}"
        )

    @property
    def worker_database_url(self) -> str:
        """Least-privilege worker SQLAlchemy URL (DML only)."""
        user = quote_plus(self.postgres_worker_user)
        pwd = quote_plus(self.postgres_worker_password)
        return (
            f"postgresql+psycopg://{user}:{pwd}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
            f"?sslmode={self.postgres_sslmode}"
        )

    @property
    def redis_celery_url(self) -> str:
        auth = f":{quote_plus(self.redis_password)}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db_celery}"

    @property
    def redis_results_url(self) -> str:
        auth = f":{quote_plus(self.redis_password)}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db_results}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
