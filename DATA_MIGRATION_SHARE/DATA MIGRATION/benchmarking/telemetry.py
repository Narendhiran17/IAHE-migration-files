"""
Telemetry Instrumentation for NetSuite ODBC Queries and Zoho API Requests.
Captures high-resolution execution durations, row counts, HTTP status codes, and credit usage.
"""
import time
from typing import Optional, Dict, List, Any

class TelemetryTracker:
    """
    In-memory performance and telemetry instrumentation collector.
    """
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(TelemetryTracker, cls).__new__(cls)
            cls._instance.reset()
        return cls._instance

    def reset(self):
        self.start_time: float = time.perf_counter()
        self.end_time: Optional[float] = None
        self.records_processed: int = 0
        self.odbc_queries: List[Dict[str, Any]] = []
        self.zoho_crm_calls: List[Dict[str, Any]] = []
        self.zoho_books_calls: List[Dict[str, Any]] = []
        self.credits_remaining_last: Optional[int] = None
        self.total_estimated_credits: int = 0

    def start(self):
        self.start_time = time.perf_counter()
        self.end_time = None

    def stop(self):
        self.end_time = time.perf_counter()

    def record_record_processed(self, count: int = 1):
        self.records_processed += count

    def record_odbc_query(self, query: str, duration_sec: float, row_count: int = 0):
        self.odbc_queries.append({
            "query": query[:120].replace("\n", " ").strip() + ("..." if len(query) > 120 else ""),
            "duration_ms": duration_sec * 1000.0,
            "row_count": row_count,
            "timestamp": time.time()
        })

    def record_zoho_crm_call(self, method: str, endpoint: str, duration_sec: float,
                             status_code: int, credits_remaining: Optional[int] = None,
                             credits_cost: int = 1):
        if credits_remaining is not None:
            self.credits_remaining_last = credits_remaining
        self.total_estimated_credits += credits_cost

        self.zoho_crm_calls.append({
            "method": method.upper(),
            "endpoint": endpoint,
            "duration_ms": duration_sec * 1000.0,
            "status_code": status_code,
            "credits_cost": credits_cost,
            "credits_remaining": credits_remaining,
            "timestamp": time.time()
        })

    def record_zoho_books_call(self, method: str, endpoint: str, duration_sec: float, status_code: int):
        self.zoho_books_calls.append({
            "method": method.upper(),
            "endpoint": endpoint,
            "duration_ms": duration_sec * 1000.0,
            "status_code": status_code,
            "timestamp": time.time()
        })

# Global singleton accessor
def get_telemetry() -> TelemetryTracker:
    return TelemetryTracker()
