"""
FastAPI Control Plane Entrypoint.
Provides liveness, readiness (PostgreSQL + Redis + CDC publication), and Prometheus metrics.
"""
from fastapi import FastAPI, status
from fastapi.responses import JSONResponse
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response
from sqlalchemy import text
import redis

from app.api.dlq import router as dlq_router
from app.config.settings import get_settings
from app.connectors.postgres.session import get_engine

settings = get_settings()

app = FastAPI(
    title="NetSuite → PostgreSQL → CRM Integration Platform",
    version="0.1.0",
)
app.include_router(dlq_router)


@app.get("/health/live", tags=["health"])
def health_live():
    return {"status": "ok", "service": settings.app_name, "env": settings.migration_env}


@app.get("/health/ready", tags=["health"])
def health_ready():
    checks = {"postgres": "unknown", "redis": "unknown", "cdc_publication": "unknown"}
    healthy = True

    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            checks["postgres"] = "ok"
            pub = conn.execute(
                text("SELECT 1 FROM pg_publication WHERE pubname = 'crm_cdc_pub'")
            ).fetchone()
            checks["cdc_publication"] = "ok" if pub else "missing"
            if not pub:
                healthy = False
    except Exception as exc:
        checks["postgres"] = f"error: {type(exc).__name__}"
        healthy = False

    try:
        r = redis.from_url(settings.redis_celery_url, socket_connect_timeout=2)
        r.ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {type(exc).__name__}"
        healthy = False

    code = status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=code, content={"status": "ready" if healthy else "degraded", "checks": checks})


@app.get("/metrics", tags=["monitoring"])
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
