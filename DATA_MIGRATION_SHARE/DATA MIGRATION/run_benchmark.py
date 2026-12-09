"""
Entry Point: Performance Benchmarking & Telemetry Report (R4).
Usage:
    python run_benchmark.py
"""
import argparse
import sys
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from poc.full_customer_poc import FullCustomerPOC
from benchmarking.metrics_collector import MetricsCollector
from benchmarking.benchmark_report import BenchmarkReport

def main():
    parser = argparse.ArgumentParser(description="Run Performance Benchmarking & Generate Telemetry Report")
    parser.add_argument("--customer", type=str, default="3458", help="NetSuite Customer ID to benchmark (default: 3458)")
    parser.add_argument("--report-file", type=str, default="benchmark_performance_report.txt", help="Path to save report output")
    args = parser.parse_args()

    cid = 167 if args.customer in ["3458", "167"] else int(args.customer)

    print("=" * 78)
    print("   EXECUTING BENCHMARKED MIGRATION WORKLOAD")
    print("=" * 78)

    poc = FullCustomerPOC()
    poc.run(customer_id=cid)

    # Collect metrics & generate report
    collector = MetricsCollector()
    metrics = collector.collect()
    report_text = BenchmarkReport.generate_report(metrics)

    print("\n" + report_text)

    # Save to disk
    report_path = os.path.join(BASE_DIR, args.report_file)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)
    print(f"\n[OK] Benchmark Report saved to: {report_path}")

    sys.exit(0)

if __name__ == "__main__":
    main()
