"""
Unit tests for CustomerTransformer and CustomerValidator (Module D).
"""
from decimal import Decimal
import pytest

from app.transformation.customer_transformer import normalize_customer_record
from app.validation.customer_validator import validate_normalized_customer


def test_normalize_customer_handles_netsuite_types_and_deterministic_hash():
    raw_1 = {
        "id": 167,
        "entityid": "3458",
        "isperson": "T",
        "firstname": "Mariann",
        "lastname": "Sisco",
        "email": "mariann@example.com",
        "isinactive": "F",
        "currency": "usd",
        "balance": "125.5",
        "overduebalance": None,
        "datecreated": "2025-01-15 10:00:00",
        "lastmodifieddate": "2026-01-01 12:00:00",
        "addresses": [
            {
                "addressbookid": "901",
                "defaultbilling": "T",
                "defaultshipping": "F",
                "addr1": "100 Main St",
                "city": "Austin",
                "state": "TX",
                "zip": "78701",
                "country": "US",
            }
        ],
    }
    raw_2 = {**raw_1, "lastmodifieddate": "2026-02-01 12:00:00"}

    n1 = normalize_customer_record(raw_1)
    n2 = normalize_customer_record(raw_2)

    assert n1["netsuite_id"] == "167"
    assert n1["customer_type"] == "INDIVIDUAL"
    assert n1["display_name"] == "3458 - Mariann Sisco"
    assert n1["currency_code"] == "USD"
    assert n1["balance"] == Decimal("125.5000")
    assert n1["overdue_balance"] == Decimal("0.0000")
    assert n1["is_inactive"] is False
    assert len(n1["addresses"]) == 1
    assert n1["addresses"][0]["is_default_billing"] is True
    assert n1["payload_hash"] == n2["payload_hash"]


def test_normalize_customer_raises_on_bad_decimal():
    with pytest.raises(ValueError, match="Invalid decimal"):
        normalize_customer_record({"id": 1, "balance": "not-a-number"})


def test_validator_separates_invalid_warning_and_valid():
    ok, status, issues = validate_normalized_customer({"netsuite_id": "1", "display_name": "Acme", "email": "a@b.com"})
    assert ok is True and status == "VALID" and issues == []

    ok, status, issues = validate_normalized_customer({"netsuite_id": "1", "display_name": "Acme", "email": "bad-email"})
    assert ok is True and status == "WARNING" and len(issues) == 1

    ok, status, issues = validate_normalized_customer({"netsuite_id": "", "display_name": "Acme"})
    assert ok is False and status == "INVALID" and len(issues) == 1
