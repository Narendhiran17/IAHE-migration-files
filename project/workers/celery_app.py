"""
Celery Application Configuration using Redis Broker & Result Backend.
"""
from celery import Celery
from app.config.settings import get_settings

settings = get_settings()

celery_app = Celery(
    "integration_platform",
    broker=settings.redis_celery_url,
    backend=settings.redis_results_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)
