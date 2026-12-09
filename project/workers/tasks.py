"""
Celery Tasks for NetSuite Incremental Sync and Redis CDC -> CRM Delivery.
"""
import redis

from app.cdc.stream_consumer import RedisCDCStreamConsumer
from app.config.settings import get_settings
from app.connectors.crm.zoho_crm_client import ZohoCRMClient
from app.connectors.netsuite.suiteql_client import NetSuiteSuiteQLClient
from app.connectors.postgres.session import get_session_factory
from app.extraction.customer_extractor import CustomerExtractor
from app.synchronization.crm_sync_worker import CRMSyncWorker
from app.synchronization.incremental_sync import CustomerIncrementalSync
from workers.celery_app import celery_app


@celery_app.task(name="workers.tasks.sync_netsuite_customers_incremental")
def sync_netsuite_customers_incremental():
    settings = get_settings()
    extractor = CustomerExtractor(backend=NetSuiteSuiteQLClient(settings=settings))
    syncer = CustomerIncrementalSync(
        session_factory=get_session_factory(use_worker_role=True),
        extractor=extractor,
    )
    return syncer.run_incremental_cycle()


@celery_app.task(name="workers.tasks.consume_cdc_stream_to_crm")
def consume_cdc_stream_to_crm(batch_size: int = 100):
    settings = get_settings()
    r = redis.from_url(settings.redis_celery_url)
    consumer = RedisCDCStreamConsumer(redis_client=r, stream_key=settings.redis_cdc_stream_key)
    worker = CRMSyncWorker(
        session_factory=get_session_factory(use_worker_role=True),
        crm_client=ZohoCRMClient(settings=settings),
        settings=settings,
    )
    return consumer.poll_and_process(handler=worker.process_batch, batch_size=batch_size, block_ms=500)
