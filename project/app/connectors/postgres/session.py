"""
SQLAlchemy Engine & Session Factory for PostgreSQL.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from app.config.settings import get_settings


class Base(DeclarativeBase):
    """Base declarative class for all integration platform ORM models."""
    pass


def get_engine(use_worker_role: bool = False):
    settings = get_settings()
    url = settings.worker_database_url if use_worker_role else settings.database_url
    return create_engine(url, pool_pre_ping=True, pool_size=10, max_overflow=20)


def get_session_factory(use_worker_role: bool = False):
    engine = get_engine(use_worker_role=use_worker_role)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_voided_engine():
    settings = get_settings()
    return create_engine(settings.voided_database_url, pool_pre_ping=True, pool_size=5, max_overflow=10)


def get_voided_session_factory():
    engine = get_voided_engine()
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)
