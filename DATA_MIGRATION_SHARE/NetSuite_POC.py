import os
import sys
from typing import Dict, List, Any, Tuple

import pyodbc


REQUIRED_SETTINGS = {
    "NETSUITE_ACCOUNT_ID": "698760",
    "NETSUITE_USER": "scott.lix@iconatg.com",
    "NETSUITE_PASSWORD": "cMsphS4gK!1KXuNl",
    "ROLE_ID": "1233",
    "DSN_NAME": "NetSuite",
    "DRIVER_NAME": "NetSuite Drivers 64bit",
    "DEFAULT_TABLE": "customerContactRole",  # 'customerContactRole' contains contact/name/email in this NetSuite role
}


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


def list_available_drivers() -> List[str]:
    drivers = pyodbc.drivers()
    print("Available ODBC drivers:")
    for driver in drivers:
        print(f"  - {driver}")
    return drivers


def fetch_records(cursor, table: str, limit: int = 10) -> Tuple[List[str], List[Any]]:
    # NetSuite SuiteAnalytics Connect (OpenAccess SQL Engine) uses Oracle ROWNUM syntax
    query = f"SELECT * FROM {table} WHERE ROWNUM <= {limit}"
    print(f"Executing query: {query}")
    cursor.execute(query)
    columns = [column[0] for column in cursor.description]
    rows = cursor.fetchall()
    return columns, rows


def main() -> None:
    connection = None
    try:
        validate_settings(REQUIRED_SETTINGS)
        conn_str = build_connection_string(REQUIRED_SETTINGS)

        print("Attempting to establish connection to NetSuite...")
        connection = pyodbc.connect(conn_str, timeout=30, autocommit=True)
        print("Connection established successfully.\n")

        cursor = connection.cursor()
        table_name = REQUIRED_SETTINGS.get("DEFAULT_TABLE", "customerContactRole")
        columns, rows = fetch_records(cursor, table_name, limit=10)

        print(f"\nColumns ({len(columns)}): {columns}\n")
        print(f"Fetched {len(rows)} record(s) from '{table_name}' table:\n")

        for i, row in enumerate(rows, start=1):
            print(f"Record {i}:")
            for col, value in zip(columns, row):
                print(f"    {col}: {value}")
            print("-" * 40)

        cursor.close()

    except pyodbc.Error as db_error:
        print("\nODBC database error occurred.")
        print(f"  Error details: {db_error}")
    except ValueError as val_error:
        print(f"\nConfiguration error: {val_error}")
    except Exception as exc:
        print(f"\nUnexpected error occurred: {type(exc).__name__}: {exc}")
    finally:
        if connection is not None:
            try:
                connection.close()
                print("\nConnection closed.")
            except pyodbc.Error:
                pass


if __name__ == "__main__":
    main()
