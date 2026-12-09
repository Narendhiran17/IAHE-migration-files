"""
Change Data Capture (CDC) proof-of-concept for NetSuite via ODBC.

This script implements an *incremental / delta* extraction strategy based on a
high-water-mark (watermark) column. Instead of pulling the full table every run,
it only fetches rows that were created or modified since the last successful run.

Strategy
--------
1. Persist a "watermark" (the max value of a monotonically increasing column such
   as `lastModifiedDate`) to a local JSON state file after each successful run.
2. On the next run, read that watermark and query only rows where
   `lastModifiedDate > watermark` (plus newly created rows via `dateCreated`).
3. Emit the delta rows, then advance the watermark to the newest value seen.

This is the classic "timestamp-based CDC" approach. It requires the source table
to expose a reliable last-modified timestamp column, which NetSuite records do
(e.g. `lastModifiedDate`).

Connection details are intentionally mirrored from `netsuite_odbc_poc.py`.
"""

import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import pyodbc


# ---------------------------------------------------------------------------
# Configuration (mirrors NetSuite_POC.py)
# ---------------------------------------------------------------------------
REQUIRED_SETTINGS = {
    "NETSUITE_ACCOUNT_ID": "698760",
    "NETSUITE_USER": "scott.lix@iconatg.com",
    "NETSUITE_PASSWORD": "cMsphS4gK!1KXuNl",
    "ROLE_ID": "1233",
    "DSN_NAME": "NetSuite",
    "DRIVER_NAME": "NetSuite Drivers 64bit",
}

# CDC configuration
CDC_CONFIG = {
    # Table to capture changes from.
    "TABLE": "Customer",
    # Column used as the change-tracking watermark. Must be a timestamp that
    # NetSuite updates whenever a row changes.
    "WATERMARK_COLUMN": "lastmodifieddate",
    # Optional secondary column to also catch brand-new rows.
    "CREATED_COLUMN": "datecreated",
    # Primary key column, used for stable ordering / de-duplication.
    "KEY_COLUMN": "id",
    # Specific columns to project for fast execution (avoids 300+ field evaluation).
    # Use ["*"] to select all columns.
    "COLUMNS": ["id", "entityid", "email", "datecreated", "lastmodifieddate"],
    # Max rows to pull per batch (keeps memory + query time bounded).
    "BATCH_SIZE": 10,
    # Local file where the last watermark is stored between runs.
    "STATE_FILE": os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "cdc_state.json"
    ),
    # Watermark to use on the very first run (no state yet).
    "INITIAL_WATERMARK": "2024-01-01 00:00:00",
}


# ---------------------------------------------------------------------------
# Connection helpers (reused from NetSuite_POC.py)
# ---------------------------------------------------------------------------
def validate_settings(settings: Dict[str, str]) -> None:
    required_keys = ["NETSUITE_USER", "NETSUITE_PASSWORD"]
    missing = [key for key in required_keys if not settings.get(key)]
    if missing:
        raise ValueError(
            f"Missing required connection settings: {', '.join(missing)}"
        )


def build_connection_string(settings: Dict[str, str]) -> str:
    """
    Builds an ODBC connection string:
    1. If the DSN 'NetSuite' exists in ODBC Data Sources, connect using the DSN.
    2. Otherwise, auto-detect the NetSuite driver and connect DSN-less.
    """
    available_dsns = pyodbc.dataSources()
    available_drivers = pyodbc.drivers()

    dsn_name = settings.get("DSN_NAME", "NetSuite")
    user = settings["NETSUITE_USER"]
    pwd = settings["NETSUITE_PASSWORD"]

    # 1. Prefer configured System / User DSN
    if dsn_name in available_dsns:
        print(f"Connecting via ODBC DSN: '{dsn_name}'...")
        return f"DSN={dsn_name};UID={user};PWD={pwd};"

    # 2. Look for installed NetSuite driver
    driver_name = settings.get("DRIVER_NAME", "NetSuite Drivers 64bit")
    matched_driver = None
    for d in available_drivers:
        if "netsuite" in d.lower():
            matched_driver = d
            break

    driver_to_use = matched_driver or driver_name
    print(f"Connecting via ODBC Driver: '{driver_to_use}'...")

    account_id = settings.get("NETSUITE_ACCOUNT_ID", "698760")
    role_id = settings.get("ROLE_ID", "1233")

    conn_str = (
        f"DRIVER={{{driver_to_use}}};"
        f"Host={account_id}.connect.api.netsuite.com;"
        "Port=1708;"
        "ServerDataSource=NetSuite2.com;"
        "Encrypted=1;"
        f"CustomProperties=AccountID={account_id};RoleID={role_id};"
        f"UID={user};"
        f"PWD={pwd};"
    )
    return conn_str


# ---------------------------------------------------------------------------
# CDC state management
# ---------------------------------------------------------------------------
def load_watermark(config: Dict[str, Any]) -> str:
    """Read the last persisted watermark, or fall back to the initial value."""
    state_file = config["STATE_FILE"]
    table = config["TABLE"]
    if os.path.exists(state_file):
        try:
            with open(state_file, "r", encoding="utf-8") as handle:
                state = json.load(handle)
            watermark = state.get(table, {}).get("watermark")
            if watermark:
                print(f"Loaded watermark for '{table}': {watermark}")
                return watermark
        except (json.JSONDecodeError, OSError) as exc:
            print(f"Warning: could not read state file ({exc}); using initial watermark.")
    print(f"No prior watermark for '{table}'; using initial: {config['INITIAL_WATERMARK']}")
    return config["INITIAL_WATERMARK"]


def save_watermark(config: Dict[str, Any], new_watermark: str, rows_captured: int) -> None:
    """Persist the newest watermark so the next run only fetches newer rows."""
    state_file = config["STATE_FILE"]
    table = config["TABLE"]

    state: Dict[str, Any] = {}
    if os.path.exists(state_file):
        try:
            with open(state_file, "r", encoding="utf-8") as handle:
                state = json.load(handle)
        except (json.JSONDecodeError, OSError):
            state = {}

    state[table] = {
        "watermark": new_watermark,
        "last_run_utc": datetime.now(timezone.utc).isoformat(),
        "rows_captured_last_run": rows_captured,
    }

    with open(state_file, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2)
    print(f"Saved new watermark for '{table}': {new_watermark}")


# ---------------------------------------------------------------------------
# CDC extraction
# ---------------------------------------------------------------------------
def build_delta_query(config: Dict[str, Any], watermark: str) -> str:
    """Build a SQL query that returns only rows changed since the watermark."""
    table = config["TABLE"]
    wm_col = config["WATERMARK_COLUMN"]
    key_col = config.get("KEY_COLUMN", "id")
    batch = config["BATCH_SIZE"]
    cols_config = config.get("COLUMNS", ["*"])
    cols_clause = ", ".join(cols_config) if isinstance(cols_config, list) else cols_config

    # In NetSuite SuiteAnalytics Connect (OpenAccess SQL Engine):
    # - TOP is specified without parentheses: SELECT TOP <batch> ...
    # - Timestamps are expressed via standard ODBC timestamp escape: {ts 'YYYY-MM-DD HH:MI:SS'}
    # - In NetSuite, newly created records have lastmodifieddate set to their creation time,
    #   so filtering on lastmodifieddate captures both creations and modifications while
    #   allowing NetSuite to utilize the index and avoid full-table scans.
    query = (
        f"SELECT TOP {batch} {cols_clause} "
        f"FROM {table} "
        f"WHERE {wm_col} > {{ts '{watermark}'}} "
        f"ORDER BY {wm_col} ASC, {key_col} ASC"
    )
    return query


def fetch_delta(
    cursor, config: Dict[str, Any], watermark: str
) -> Tuple[List[str], List[Any], Optional[str]]:
    """
    Execute the delta query and return (columns, rows, new_watermark).

    new_watermark is the max watermark value observed in the returned rows,
    or None if there were no changes.
    """
    query = build_delta_query(config, watermark)
    print(f"\nExecuting delta query:\n  {query}\n")

    cursor.execute(query)
    columns = [column[0] for column in cursor.description]
    rows = cursor.fetchall()

    wm_col = config["WATERMARK_COLUMN"]
    new_watermark: Optional[str] = None
    if rows:
        wm_indices = [i for i, c in enumerate(columns) if c.lower() == wm_col.lower()]
        if wm_indices:
            wm_index = wm_indices[0]
            # Rows are ordered ascending by watermark, so the last row holds the max.
            max_value = rows[-1][wm_index]
            if max_value is not None:
                if isinstance(max_value, datetime):
                    new_watermark = max_value.strftime("%Y-%m-%d %H:%M:%S")
                else:
                    new_watermark = str(max_value)

    return columns, rows, new_watermark


def print_delta(columns: List[str], rows: List[Any], config: Dict[str, Any]) -> None:
    if not rows:
        print("No changes detected since last run. Delta is empty.")
        return

    print(f"Captured {len(rows)} changed record(s) from '{config['TABLE']}':\n")
    print(f"Columns ({len(columns)}): {columns}\n")
    for i, row in enumerate(rows, start=1):
        print(f"Change {i}:")
        for col, value in zip(columns, row):
            print(f"    {col}: {value}")
        print("-" * 40)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run_cdc() -> None:
    connection = None
    try:
        validate_settings(REQUIRED_SETTINGS)
        conn_str = build_connection_string(REQUIRED_SETTINGS)

        # 1. Load the last watermark (where we left off).
        watermark = load_watermark(CDC_CONFIG)

        print("\nAttempting to establish connection to NetSuite...")
        connection = pyodbc.connect(conn_str, timeout=30, autocommit=True)
        print("Connection established successfully.")

        cursor = connection.cursor()

        # 2. Fetch only the delta (changed/new rows) since the watermark.
        columns, rows, new_watermark = fetch_delta(cursor, CDC_CONFIG, watermark)

        # 3. Emit the delta.
        print_delta(columns, rows, CDC_CONFIG)

        # 4. Advance and persist the watermark for the next run.
        if new_watermark and new_watermark != watermark:
            save_watermark(CDC_CONFIG, new_watermark, len(rows))
        else:
            print("Watermark unchanged; nothing to persist.")

        cursor.close()

    except pyodbc.Error as db_error:
        print("ODBC database error occurred.")
        print(f"  Error details: {getattr(db_error, 'args', None)}")
        sys.exit(1)
    except ValueError as val_error:
        print(f"Configuration error: {val_error}")
        sys.exit(1)
    except Exception as exc:
        print(f"Unexpected error occurred: {type(exc).__name__}: {exc}")
        sys.exit(1)
    finally:
        if connection is not None:
            try:
                connection.close()
                print("\nConnection closed.")
            except pyodbc.Error:
                pass


if __name__ == "__main__":
    run_cdc()
