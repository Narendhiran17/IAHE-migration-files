"""
NetSuite Read-Only Enforcement Safeguard (R5).
Guarantees strictly read-only access to NetSuite by inspecting and intercepting
every SQL statement before execution, raising immediate exceptions on any non-SELECT keyword.
"""
import re

class ReadOnlyViolationError(Exception):
    """Raised when a non-SELECT statement or mutation attempt is detected."""
    pass

class ReadOnlyGuard:
    """
    SQL Query Inspector and Validator.
    Rejects any non-SELECT statement, mutation keyword, or multi-statement injection.
    """
    FORBIDDEN_KEYWORDS = [
        "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE",
        "CREATE", "REPLACE", "MERGE", "EXEC", "EXECUTE", "GRANT",
        "REVOKE", "CALL"
    ]
    
    # Unified lexer pattern tokenizing SQL comments and single-quoted string literals in left-to-right order:
    # Group 1: Single-line comment (-- ...)
    # Group 2: Multi-line comment (/* ... */)
    # Group 3: Single-quoted string literal ('...' with '' or \' escapes)
    SQL_SANITIZE_PATTERN = re.compile(
        r"(--[^\r\n]*)|(/\*[\s\S]*?\*/)|('(''|\\.|[^'])*')",
        re.MULTILINE
    )
    COMMENT_PATTERN = SQL_SANITIZE_PATTERN

    @classmethod
    def clean_sql(cls, sql: str) -> str:
        """
        Strips SQL comments, single-quoted string literals, and excess whitespace.
        Replacing string literals with '' prevents false-positive ReadOnlyViolationError
        when mutation keywords (e.g. UPDATE, DELETE) appear inside legitimate query values.
        """
        if not sql:
            return ""

        def _replace_token(match: re.Match) -> str:
            # If group 3 (string literal) matched, sanitize to empty literal ''
            if match.group(3):
                return "''"
            # Otherwise comment matched, replace with whitespace
            return " "

        cleaned = cls.SQL_SANITIZE_PATTERN.sub(_replace_token, sql).strip()
        return cleaned

    @classmethod
    def validate_sql(cls, sql: str) -> None:
        """
        Validates that the provided SQL query is strictly a read-only SELECT statement.
        Raises ReadOnlyViolationError if any mutation or non-SELECT pattern is detected.
        """
        cleaned = cls.clean_sql(sql)
        if not cleaned:
            raise ReadOnlyViolationError("Empty SQL query rejected by ReadOnlyGuard.")

        # Check statement beginning
        tokens = cleaned.split()
        first_token = tokens[0].upper()
        if first_token != "SELECT":
            raise ReadOnlyViolationError(
                f"NetSuite Read-Only Violation: Statement must begin with SELECT, found '{first_token}'."
            )

        # Inspect statement for forbidden DDL / DML keywords
        # We search token by token or whole-word regex
        upper_sql = cleaned.upper()
        for kw in cls.FORBIDDEN_KEYWORDS:
            pattern = rf"\b{kw}\b"
            if re.search(pattern, upper_sql):
                # Allowed only if part of standard SELECT keywords, but none of FORBIDDEN_KEYWORDS are standard SELECT keywords
                raise ReadOnlyViolationError(
                    f"NetSuite Read-Only Violation: Forbidden mutation keyword '{kw}' detected in SQL."
                )

        # Ensure no chained statements with semicolons followed by queries
        if ";" in cleaned:
            parts = [p.strip() for p in cleaned.split(";") if p.strip()]
            for part in parts:
                p_tokens = part.split()
                if not p_tokens or p_tokens[0].upper() != "SELECT":
                    raise ReadOnlyViolationError(
                        f"NetSuite Read-Only Violation: Chained non-SELECT statement detected in SQL: '{part}'"
                    )


class ReadOnlyCursor:
    """Proxy around pyodbc Cursor that enforces ReadOnlyGuard on execute()."""
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql, *args, **kwargs):
        ReadOnlyGuard.validate_sql(sql)
        return self._cursor.execute(sql, *args, **kwargs)

    def executemany(self, sql, *args, **kwargs):
        ReadOnlyGuard.validate_sql(sql)
        return self._cursor.executemany(sql, *args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._cursor, name)

    def __iter__(self):
        return iter(self._cursor)


class ReadOnlyConnection:
    """Proxy around pyodbc Connection that provides ReadOnlyCursor."""
    def __init__(self, conn):
        self._conn = conn

    def cursor(self):
        return ReadOnlyCursor(self._conn.cursor())

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._conn.close()
