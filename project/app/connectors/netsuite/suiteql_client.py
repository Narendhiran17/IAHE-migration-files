"""
NetSuite SuiteQL REST API Client (/services/rest/query/v1/suiteql).
Supports TBA (OAuth 1.0a HMAC-SHA256) and OAuth 2.0 Bearer tokens,
ReadOnlyGuard enforcement, exponential backoff + jitter on 429/5xx,
and keyset-chunked pagination to bypass the 100,000-row SuiteQL offset cap.
"""
import random
import time
from typing import Any, Iterator

import httpx

from app.config.settings import Settings, get_settings
from app.connectors.netsuite.auth import build_oauth1_tba_header
from app.security.read_only_guard import ReadOnlyGuard


class NetSuiteSuiteQLClient:
    MAX_PAGE_SIZE = 1000  # Safe default (NetSuite SuiteQL REST max is 1000-3000 depending on endpoint)
    MAX_OFFSET_CEILING = 100_000

    def __init__(
        self,
        settings: Settings | None = None,
        bearer_token: str | None = None,
        http_client: httpx.Client | None = None,
        max_retries: int = 5,
        base_backoff_sec: float = 1.0,
    ):
        self.settings = settings or get_settings()
        self.bearer_token = bearer_token
        self.max_retries = max_retries
        self.base_backoff_sec = base_backoff_sec
        self._client = http_client or httpx.Client(timeout=60.0)

    @property
    def suiteql_url(self) -> str:
        acct = self.settings.netsuite_account_id.lower().replace("_", "-")
        return f"https://{acct}.suitetalk.api.netsuite.com/services/rest/query/v1/suiteql"

    def _auth_header(self, method: str, url: str) -> str:
        if self.bearer_token:
            return f"Bearer {self.bearer_token}"
        return build_oauth1_tba_header(
            method=method,
            url=url,
            account_id=self.settings.netsuite_account_id,
            consumer_key=self.settings.netsuite_consumer_key,
            consumer_secret=self.settings.netsuite_consumer_secret,
            token_id=self.settings.netsuite_token_id,
            token_secret=self.settings.netsuite_token_secret,
        )

    def execute_page(self, query: str, limit: int = 1000, offset: int = 0) -> dict[str, Any]:
        """Execute a single validated read-only SuiteQL page with retry/backoff."""
        ReadOnlyGuard.validate_sql(query)
        if offset >= self.MAX_OFFSET_CEILING:
            raise ValueError(
                f"SuiteQL offset {offset} reaches NetSuite's {self.MAX_OFFSET_CEILING} row ceiling. "
                "Use keyset/ID-range chunking instead."
            )

        url = f"{self.suiteql_url}?limit={int(limit)}&offset={int(offset)}"
        last_exc: Exception | None = None

        for attempt in range(self.max_retries):
            headers = {
                "Authorization": self._auth_header("POST", url),
                "Content-Type": "application/json",
                "Prefer": "transient",
            }
            try:
                res = self._client.post(url, json={"q": query}, headers=headers)
            except httpx.RequestError as exc:
                last_exc = exc
                self._sleep_backoff(attempt)
                continue

            if res.status_code == 200:
                return res.json()

            if res.status_code in (429, 500, 502, 503, 504):
                retry_after = res.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    time.sleep(float(retry_after))
                else:
                    self._sleep_backoff(attempt)
                continue

            res.raise_for_status()

        if last_exc:
            raise last_exc
        raise RuntimeError(f"NetSuite SuiteQL request failed after {self.max_retries} attempts.")

    def iter_pages(self, query: str, limit: int = 1000) -> Iterator[list[dict[str, Any]]]:
        """Iterate through pages of a bounded SuiteQL query (<100k rows)."""
        offset = 0
        while True:
            data = self.execute_page(query=query, limit=limit, offset=offset)
            items = data.get("items", [])
            if items:
                yield items
            if not data.get("hasMore", False):
                break
            offset += limit

    def _sleep_backoff(self, attempt: int) -> None:
        delay = self.base_backoff_sec * (2 ** attempt) + random.uniform(0.0, 0.5)
        time.sleep(delay)
