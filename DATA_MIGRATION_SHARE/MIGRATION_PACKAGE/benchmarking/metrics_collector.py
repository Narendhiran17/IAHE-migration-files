"""
Metrics Collector & Throughput Calculator (R4).
Computes Records Per Minute (RPM), latency distributions, credit consumption, and capacity forecasts.
"""
import time
from typing import Dict, Any
from .telemetry import TelemetryTracker, get_telemetry

class MetricsCollector:
    """
    Analyzes telemetry records to produce structured migration performance metrics.
    """
    def __init__(self, tracker: TelemetryTracker = None):
        self.tracker = tracker or get_telemetry()

    def collect(self) -> Dict[str, Any]:
        t = self.tracker
        end_time = t.end_time or time.perf_counter()
        total_seconds = max(0.001, end_time - t.start_time)

        # Records per minute (Fix: Strict zero throughput when 0 records processed)
        actual_records = t.records_processed
        rpm = (actual_records / total_seconds) * 60.0 if actual_records > 0 else 0.0

        # NetSuite ODBC Metrics
        odbc_count = len(t.odbc_queries)
        odbc_total_duration = sum(q["duration_ms"] for q in t.odbc_queries)
        odbc_avg_latency = (odbc_total_duration / odbc_count) if odbc_count > 0 else 0.0
        odbc_total_rows = sum(q["row_count"] for q in t.odbc_queries)

        # Zoho CRM Metrics
        crm_count = len(t.zoho_crm_calls)
        crm_total_duration = sum(c["duration_ms"] for c in t.zoho_crm_calls)
        crm_avg_latency = (crm_total_duration / crm_count) if crm_count > 0 else 0.0
        crm_credits_consumed = t.total_estimated_credits
        crm_status_codes = {}
        for c in t.zoho_crm_calls:
            sc = c["status_code"]
            crm_status_codes[sc] = crm_status_codes.get(sc, 0) + 1

        # Zoho Books Metrics
        books_count = len(t.zoho_books_calls)
        books_total_duration = sum(b["duration_ms"] for b in t.zoho_books_calls)
        books_avg_latency = (books_total_duration / books_count) if books_count > 0 else 0.0

        # Efficiency & Capacity Projections (Safe division safeguard for credits)
        records_divisor = max(1, actual_records)
        credits_per_record = (crm_credits_consumed / records_divisor) if actual_records > 0 else 0.0
        
        # Enterprise Tier standard: 50,000 base credits per day
        daily_credit_allowance = 50000
        safe_daily_buffer = 0.85
        if credits_per_record > 0:
            daily_capacity_unbatched = int((daily_credit_allowance / credits_per_record) * safe_daily_buffer)
        else:
            daily_capacity_unbatched = 50000

        # Batched projection (assuming 1.2 credits/record with batch size 100)
        daily_capacity_batched = int((daily_credit_allowance / 1.2) * safe_daily_buffer)

        return {
            "elapsed_seconds": round(total_seconds, 2),
            "records_processed": t.records_processed,
            "rpm": round(rpm, 2),
            "odbc": {
                "total_queries": odbc_count,
                "total_duration_ms": round(odbc_total_duration, 2),
                "avg_latency_ms": round(odbc_avg_latency, 2),
                "total_rows": odbc_total_rows
            },
            "zoho_crm": {
                "total_requests": crm_count,
                "total_duration_ms": round(crm_total_duration, 2),
                "avg_latency_ms": round(crm_avg_latency, 2),
                "credits_consumed": crm_credits_consumed,
                "credits_per_record": round(credits_per_record, 2),
                "last_credits_remaining": t.credits_remaining_last,
                "status_code_breakdown": crm_status_codes
            },
            "zoho_books": {
                "total_requests": books_count,
                "total_duration_ms": round(books_total_duration, 2),
                "avg_latency_ms": round(books_avg_latency, 2)
            },
            "capacity_forecast": {
                "daily_allowance_credits": daily_credit_allowance,
                "max_daily_capacity_unbatched": daily_capacity_unbatched,
                "max_daily_capacity_batched": daily_capacity_batched
            }
        }
