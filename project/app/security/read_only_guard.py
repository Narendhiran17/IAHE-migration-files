"""
NetSuite Read-Only SQL Enforcement Safeguard (R5).
Inspects and intercepts every SQL statement before execution, rejecting any
non-SELECT statement, DDL/DML keyword, or chained non-SELECT statement.
"""
import re


class ReadOnlyViolationError(Exception):
    """Raised when a non-SELECT statement or mutation attempt is detected."""
    pass


class ReadOnlyGuard:
    FORBIDDEN_KEYWORDS = (
        "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE",
        "CREATE", "REPLACE", "MERGE", "EXEC", "EXECUTE", "GRANT",
        "REVOKE", "CALL",
    )

    SQL_SANITIZE_PATTERN = re.compile(
        r"(--[^\r\n]*)|(/\*[\s\S]*?\*/)|('(''|\\.|[^'])*')",
        re.MULTILINE,
    )

    @classmethod
    def clean_sql(cls, sql: str) -> str:
        """Strip SQL comments and replace single-quoted literals with ''."""
        if not sql:
            return ""

        def _replace(match: re.Match) -> str:
            return "''" if match.group(3) else " "

        return cls.SQL_SANITIZE_PATTERN.sub(_replace, sql).strip()

    @classmethod
    def validate_sql(cls, sql: str) -> None:
        """Validate that SQL is strictly a read-only SELECT statement."""
        cleaned = cls.clean_sql(sql)
        if not cleaned:
            raise ReadOnlyViolationError("Empty SQL query rejected by ReadOnlyGuard.")

        tokens = cleaned.split()
        first_token = tokens[0].upper()
        if first_token != "SELECT":
            raise ReadOnlyViolationError(
                f"NetSuite Read-Only Violation: Statement must begin with SELECT, found '{first_token}'."
            )

        upper_sql = cleaned.upper()
        for kw in cls.FORBIDDEN_KEYWORDS:
            if re.search(rf"\b{kw}\b", upper_sql):
                raise ReadOnlyViolationError(
                    f"NetSuite Read-Only Violation: Forbidden mutation keyword '{kw}' detected in SQL."
                )

        if ";" in cleaned:
            parts = [p.strip() for p in cleaned.split(";") if p.strip()]
            for part in parts:
                p_tokens = part.split()
                if not p_tokens or p_tokens[0].upper() != "SELECT":
                    raise ReadOnlyViolationError(
                        f"NetSuite Read-Only Violation: Chained non-SELECT statement detected: '{part}'"
                    )


class ReadOnlyCursor:
    """Proxy around pyodbc Cursor enforcing ReadOnlyGuard on execute()."""

    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql: str, *args, **kwargs):
        ReadOnlyGuard.validate_sql(sql)
        return self._cursor.execute(sql, *args, **kwargs)

    def executemany(self, sql: str, *args, **kwargs):
        ReadOnlyGuard.validate_sql(sql)
        return self._cursor.executemany(sql, *args, **kwargs)

    def __getattr__(self, name: str):
        return getattr(self._cursor, name)

    def __iter__(self):
        return iter(self._cursor)


class ReadOnlyConnection:
    """Proxy around pyodbc Connection returning ReadOnlyCursor."""

    def __init__(self, conn):
        self._conn = conn

    def cursor(self) -> ReadOnlyCursor:
        return ReadOnlyCursor(self._conn.cursor())

    def close(self) -> None:
        self._conn.close()
