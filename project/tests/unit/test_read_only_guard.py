"""
Unit tests for NetSuite ReadOnlyGuard (R5).
"""
import pytest
from app.security.read_only_guard import ReadOnlyGuard, ReadOnlyViolationError


def test_allows_valid_select_with_string_literals_containing_keywords():
    sql = "SELECT id, email FROM customer WHERE comments != 'DELETE OR UPDATE' -- ignore DROP"
    ReadOnlyGuard.validate_sql(sql)


@pytest.mark.parametrize(
    "bad_sql",
    [
        "",
        "   ",
        "DELETE FROM customer WHERE id = 1",
        "UPDATE customer SET email = 'x' WHERE id = 1",
        "INSERT INTO customer (id) VALUES (1)",
        "DROP TABLE customer",
        "SELECT * FROM customer; DELETE FROM customer",
        "/* comment */ EXEC sp_executesql",
    ],
)
def test_blocks_non_select_and_mutation_sql(bad_sql: str):
    with pytest.raises(ReadOnlyViolationError):
        ReadOnlyGuard.validate_sql(bad_sql)
