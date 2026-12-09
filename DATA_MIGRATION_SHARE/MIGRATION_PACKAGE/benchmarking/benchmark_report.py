"""
Benchmark Performance Report Generator (R4).
Formats calculated migration metrics into clean console text and Markdown reports.
"""
from typing import Dict, Any
from .metrics_collector import MetricsCollector

class BenchmarkReport:
    """
    Renders human-readable and markdown benchmark performance summaries.
    """
    @staticmethod
    def generate_report(metrics: Dict[str, Any] = None) -> str:
        if metrics is None:
            metrics = MetricsCollector().collect()

        lines = [
            "=" * 78,
            "          NETSUITE TO ZOHO CRM / BOOKS PERFORMANCE BENCHMARK REPORT",
            "=" * 78,
            f"Execution Duration     : {metrics['elapsed_seconds']} seconds",
            f"Records Processed      : {metrics['records_processed']} customer(s)",
            f"Throughput (RPM)       : {metrics['rpm']} records / minute",
            "",
            "1. NETSUITE SUITEANALYTICS CONNECT (ODBC TBA) PERFORMANCE",
            "-" * 78,
            f"  • Total ODBC Queries Executed : {metrics['odbc']['total_queries']}",
            f"  • Total Execution Time        : {metrics['odbc']['total_duration_ms']:.2f} ms",
            f"  • Average Query Latency       : {metrics['odbc']['avg_latency_ms']:.2f} ms",
            f"  • Total Result Rows Fetched   : {metrics['odbc']['total_rows']}",
            "",
            "2. ZOHO CRM REST API CONSUMPTION & RATE LIMIT TELEMETRY",
            "-" * 78,
            f"  • Total HTTP Requests Dispatched: {metrics['zoho_crm']['total_requests']}",
            f"  • Total Request Duration        : {metrics['zoho_crm']['total_duration_ms']:.2f} ms",
            f"  • Average Request Latency       : {metrics['zoho_crm']['avg_latency_ms']:.2f} ms",
            f"  • Estimated Credits Consumed    : {metrics['zoho_crm']['credits_consumed']} credits",
            f"  • Credits per Customer Record   : {metrics['zoho_crm']['credits_per_record']:.2f} credits/record",
            f"  • Status Code Distribution      : {metrics['zoho_crm']['status_code_breakdown']}",
        ]

        if metrics['zoho_crm']['last_credits_remaining'] is not None:
            lines.append(f"  • Last X-API-Credits-Remaining  : {metrics['zoho_crm']['last_credits_remaining']}")

        lines.extend([
            "",
            "3. ZOHO BOOKS API INTEGRATION",
            "-" * 78,
            f"  • Total Invoicing Requests    : {metrics['zoho_books']['total_requests']}",
            f"  • Total Books Latency         : {metrics['zoho_books']['total_duration_ms']:.2f} ms",
            "",
            "4. CAPACITY & THROUGHPUT PROJECTIONS",
            "-" * 78,
            f"  • Daily Organization Allowance: {metrics['capacity_forecast']['daily_allowance_credits']} credits/day",
            f"  • Projected Unbatched Capacity: {metrics['capacity_forecast']['max_daily_capacity_unbatched']:,} customer profiles / day",
            f"  • Projected Batched Capacity  : {metrics['capacity_forecast']['max_daily_capacity_batched']:,} customer profiles / day",
            "=" * 78
        ])

        return "\n".join(lines)
