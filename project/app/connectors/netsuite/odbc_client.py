"""
NetSuite SuiteAnalytics Connect (ODBC - NetSuite2.com) Connector with TBA.
Enforces ReadOnlyGuard on every query and reuses the active connection.
"""
from typing import Any, Iterator

import pyodbc

from app.config.settings import Settings, get_settings
from app.connectors.netsuite.auth import generate_odbc_tba_password
from app.security.read_only_guard import ReadOnlyConnection, ReadOnlyGuard


class NetSuiteODBCClient:
    def __init__(self, settings: Settings | None = None, dsn_name: str = "NetSuite"):
        self.settings = settings or get_settings()
        self.dsn_name = dsn_name
        self._conn: ReadOnlyConnection | None = None

    def connect(self, timeout: int = 30) -> ReadOnlyConnection:
        if self._conn is not None:
            return self._conn
        token_pwd = generate_odbc_tba_password(
            account_id=self.settings.netsuite_account_id,
            consumer_key=self.settings.netsuite_consumer_key,
            consumer_secret=self.settings.netsuite_consumer_secret,
            token_id=self.settings.netsuite_token_id,
            token_secret=self.settings.netsuite_token_secret,
        )
        conn_str = (
            f"DSN={self.dsn_name};"
            f"CustomProperties=AccountID={self.settings.netsuite_account_id};"
            f"RoleID={self.settings.netsuite_role_id};"
            f"UID=TBA;"
            f"PWD={{{token_pwd}}};"
        )
        raw_conn = pyodbc.connect(conn_str, timeout=timeout, autocommit=True)
        self._conn = ReadOnlyConnection(raw_conn)
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def __enter__(self) -> "NetSuiteODBCClient":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def execute_query(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        """Execute a validated read-only SQL query and return list of row dicts."""
        ReadOnlyGuard.validate_sql(query)
        for attempt in range(2):
            try:
                conn = self.connect()
                cur = conn.cursor()
                if params:
                    cur.execute(query, params)
                else:
                    cur.execute(query)
                cols = [d[0].lower() for d in cur.description] if cur.description else []
                rows = cur.fetchall()
                return [dict(zip(cols, row)) for row in rows]
            except pyodbc.Error:
                self.close()
                if attempt == 1:
                    raise
        return []

    def iter_pages(self, query: str, limit: int = 1000) -> Iterator[list[dict[str, Any]]]:
        """Stream a validated read-only SQL query in bounded `limit`-row batches via fetchmany."""
        ReadOnlyGuard.validate_sql(query)
        conn = self.connect()
        cur = conn.cursor()
        cur.execute(query)
        cols = [d[0].lower() for d in cur.description] if cur.description else []
        while True:
            rows = cur.fetchmany(int(limit))
            if not rows:
                break
            yield [dict(zip(cols, row)) for row in rows]
