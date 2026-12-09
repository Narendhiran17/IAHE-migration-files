"""
Shared, instrumented NetSuite ODBC & Zoho CRM/Books client for demo/poc and demo/cdc.
Tracks exact API call counts, latencies, HTTP status distributions, and errors.
"""

from __future__ import annotations

import os
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

# Reuse proven config/netsuite/zoho modules from migration/ without duplicating auth logic
ROOT_DIR = Path(__file__).resolve().parents[2]
MIGRATION_DIR = ROOT_DIR / "migration"
if str(MIGRATION_DIR) not in sys.path:
    sys.path.insert(0, str(MIGRATION_DIR))

from config import ZOHO_API, ZOHO_BOOKS_ORG_ID  # noqa: E402
from netsuite import NetSuiteExtractor  # noqa: E402
from zoho import ZohoBooksClient, ZohoCRMClient, ZohoOAuthSession  # noqa: E402


@dataclass
class RunTelemetry:
    """Tracks source/target API calls, execution timing, and error/status counts."""

    started_at: float = field(default_factory=time.perf_counter)
    ns_queries: int = 0
    ns_rows: int = 0
    ns_elapsed_s: float = 0.0
    zoho_calls: int = 0
    zoho_elapsed_s: float = 0.0
    zoho_status_counts: Counter = field(default_factory=Counter)
    rate_limit_hits: int = 0
    errors: List[Dict[str, Any]] = field(default_factory=list)

    def record_ns(self, rows: int, elapsed_s: float) -> None:
        self.ns_queries += 1
        self.ns_rows += rows
        self.ns_elapsed_s += elapsed_s

    def record_zoho(self, status_code: int, elapsed_s: float, endpoint: str = "", error: str = "") -> None:
        self.zoho_calls += 1
        self.zoho_elapsed_s += elapsed_s
        self.zoho_status_counts[status_code] += 1
        if status_code == 429:
            self.rate_limit_hits += 1
        if status_code >= 400 and status_code != 404:
            self.errors.append({"endpoint": endpoint, "status": status_code, "error": error[:300]})

    def summary(self, records_processed: int = 1) -> Dict[str, Any]:
        total_s = round(time.perf_counter() - self.started_at, 3)
        n = max(records_processed, 1)
        return {
            "total_elapsed_s": total_s,
            "records_processed": records_processed,
            "avg_s_per_record": round(total_s / n, 3),
            "netsuite_queries": self.ns_queries,
            "netsuite_rows_fetched": self.ns_rows,
            "netsuite_elapsed_s": round(self.ns_elapsed_s, 3),
            "zoho_api_calls": self.zoho_calls,
            "zoho_elapsed_s": round(self.zoho_elapsed_s, 3),
            "zoho_status_distribution": dict(self.zoho_status_counts),
            "rate_limit_429_hits": self.rate_limit_hits,
            "error_count": len(self.errors),
            "errors": self.errors[:20],
        }


class InstrumentedZohoCRM(ZohoCRMClient):
    """ZohoCRMClient with per-request telemetry instrumentation."""

    def __init__(self, telemetry: RunTelemetry) -> None:
        super().__init__(auth=ZohoOAuthSession())
        self.telemetry = telemetry
        orig_request = self.auth.request

        def tracked_request(method: str, url: str, **kwargs: Any):
            t0 = time.perf_counter()
            resp = orig_request(method, url, **kwargs)
            dt_s = time.perf_counter() - t0
            err = "" if resp.status_code < 400 else resp.text[:250]
            self.telemetry.record_zoho(resp.status_code, dt_s, endpoint=f"{method} {url}", error=err)
            return resp

        self.auth.request = tracked_request  # type: ignore[method-assign]


class InstrumentedNetSuite(NetSuiteExtractor):
    """NetSuiteExtractor with per-query telemetry instrumentation."""

    def __init__(self, telemetry: RunTelemetry) -> None:
        super().__init__()
        self.telemetry = telemetry

    def query(self, sql: str, params=()) -> List[Dict[str, Any]]:
        t0 = time.perf_counter()
        rows = super().query(sql, params)
        self.telemetry.record_ns(len(rows), time.perf_counter() - t0)
        return rows


def check_environment_safety(target_env: str, dry_run: bool) -> None:
    """
    Prevent accidental live writes to production unless explicitly confirmed.
    Checks APP_ENV / ZOHO_ENV; requires --env prod for live writes when configured.
    """
    active_env = os.environ.get("APP_ENV", os.environ.get("ZOHO_ENV", "sandbox")).lower()
    if not dry_run and target_env == "sandbox" and active_env == "prod":
        raise RuntimeError(
            "Safety guard: APP_ENV=prod is set while --env sandbox was requested. "
            "Pass --env prod explicitly or use --dry."
        )
