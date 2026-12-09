"""
Unit tests for NetSuite TBA / OAuth 1.0a signing and SuiteQL REST retry/pagination.
"""
import httpx
import pytest

from app.config.settings import Settings
from app.connectors.netsuite.auth import build_oauth1_tba_header, generate_odbc_tba_password
from app.connectors.netsuite.suiteql_client import NetSuiteSuiteQLClient


def test_generate_odbc_tba_password_format():
    pwd = generate_odbc_tba_password(
        account_id="123456",
        consumer_key="ck",
        consumer_secret="cs",
        token_id="tid",
        token_secret="ts",
        nonce="abc123",
        timestamp="1700000000",
    )
    parts = pwd.split("&")
    assert len(parts) == 7
    assert parts[:5] == ["123456", "ck", "tid", "abc123", "1700000000"]
    assert parts[6] == "HMAC-SHA256"


def test_build_oauth1_tba_header_contains_realm_and_signature():
    header = build_oauth1_tba_header(
        method="POST",
        url="https://123456-sb1.suitetalk.api.netsuite.com/services/rest/query/v1/suiteql?limit=10&offset=0",
        account_id="123456_sb1",
        consumer_key="ck",
        consumer_secret="cs",
        token_id="tid",
        token_secret="ts",
        nonce="nonce1",
        timestamp="1700000000",
    )
    assert header.startswith('OAuth realm="123456_SB1"')
    assert 'oauth_signature_method="HMAC-SHA256"' in header
    assert 'oauth_signature="' in header


def test_suiteql_client_retries_429_and_paginates():
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        if "offset=0" in str(request.url):
            return httpx.Response(200, json={"items": [{"id": 1}, {"id": 2}], "hasMore": True})
        return httpx.Response(200, json={"items": [{"id": 3}], "hasMore": False})

    settings = Settings(
        netsuite_account_id="123456",
        netsuite_consumer_key="ck",
        netsuite_consumer_secret="cs",
        netsuite_token_id="tid",
        netsuite_token_secret="ts",
    )
    client = NetSuiteSuiteQLClient(
        settings=settings,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        base_backoff_sec=0.0,
    )
    pages = list(client.iter_pages("SELECT id FROM customer", limit=2))
    assert pages == [[{"id": 1}, {"id": 2}], [{"id": 3}]]
    assert calls["count"] == 3


def test_suiteql_client_rejects_offset_at_100k_ceiling():
    settings = Settings(netsuite_account_id="123456")
    client = NetSuiteSuiteQLClient(settings=settings)
    with pytest.raises(ValueError, match="100000"):
        client.execute_page("SELECT id FROM customer", limit=1000, offset=100_000)
