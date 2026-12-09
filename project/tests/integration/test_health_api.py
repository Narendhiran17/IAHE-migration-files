"""
API tests for FastAPI control plane (/health/live and /metrics).
"""
from fastapi.testclient import TestClient
from app.api.main import app


def test_health_live_returns_200():
    client = TestClient(app)
    res = client.get("/health/live")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"


def test_metrics_endpoint_returns_prometheus_format():
    client = TestClient(app)
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "python_info" in res.text or "process_" in res.text or res.text != ""
