"""
Customer Data Transformation Engine (Module D).
Normalizes raw NetSuite customer records into canonical core.customers structures,
preserving deterministic SHA-256 payload_hash for idempotency and CDC suppression.
"""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from typing import Any


def parse_ns_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    s = str(value).strip().upper()
    if s in ("T", "TRUE", "1", "Y", "YES"):
        return True
    if s in ("F", "FALSE", "0", "N", "NO"):
        return False
    return default


def parse_decimal(value: Any, default: Decimal = Decimal("0.0000")) -> Decimal:
    if value is None or str(value).strip() == "":
        return default
    try:
        return Decimal(str(value).strip()).quantize(Decimal("0.0001"))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid decimal value: {value!r}")


def parse_ns_datetime(value: Any) -> datetime | None:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    s = str(value).strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y",
    ):
        try:
            dt = datetime.strptime(s, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise ValueError(f"Unrecognized datetime format: {value!r}")


def clean_str(value: Any, max_len: int | None = None) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    return s[:max_len] if max_len else s


def compute_payload_hash(data: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hash of a normalized dict."""
    canonical = json.dumps(data, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def normalize_customer_record(raw: dict[str, Any]) -> dict[str, Any]:
    """
    Transform a raw NetSuite customer dict into a normalized dictionary
    suitable for staging.stg_customers and core.customers.
    """
    ns_id = clean_str(raw.get("id"), 64) or ""
    entity_id = clean_str(raw.get("entityid"), 128)
    is_person = parse_ns_bool(raw.get("isperson"), default=True)
    company_name = clean_str(raw.get("companyname"), 255)
    first_name = clean_str(raw.get("firstname"), 128)
    last_name = clean_str(raw.get("lastname"), 128)
    alt_name = clean_str(raw.get("altname"), 255)

    full_name = " ".join(p for p in (first_name, last_name) if p).strip()
    base_name = full_name or company_name or alt_name or f"Customer-{ns_id}"
    display_name = f"{entity_id} - {base_name}" if entity_id else base_name
    display_name = display_name[:255]

    currency = clean_str(raw.get("currency"), 3)
    if currency:
        currency = currency.upper()

    addresses = raw.get("addresses") or []
    normalized_addresses = [
        {
            "netsuite_address_id": clean_str(a.get("addressbookid") or a.get("id") or idx, 64),
            "is_default_billing": parse_ns_bool(a.get("defaultbilling"), False),
            "is_default_shipping": parse_ns_bool(a.get("defaultshipping"), False),
            "addr1": clean_str(a.get("addr1"), 255),
            "addr2": clean_str(a.get("addr2"), 255),
            "city": clean_str(a.get("city"), 128),
            "state": clean_str(a.get("state"), 64),
            "zip": clean_str(a.get("zip"), 32),
            "country": clean_str(a.get("country"), 64),
        }
        for idx, a in enumerate(addresses, 1)
        if isinstance(a, dict)
    ]

    overdue = parse_decimal(
        raw.get("overduebalance") if raw.get("overduebalance") is not None else raw.get("overduebalancesearch")
    )
    birth_dt = parse_ns_datetime(raw.get("custentity_birth_date"))
    grad_dt = parse_ns_datetime(raw.get("custentity_graduationdate"))
    iahp_exp_dt = parse_ns_datetime(raw.get("custentity_iahp_membership_end_date"))

    normalized = {
        "netsuite_id": ns_id,
        "netsuite_entity_id": entity_id,
        "external_id": clean_str(raw.get("externalid"), 128),
        "customer_type": "INDIVIDUAL" if is_person else "COMPANY",
        "is_person": is_person,
        "salutation": clean_str(raw.get("salutation"), 32),
        "company_name": company_name,
        "first_name": first_name,
        "middle_name": clean_str(raw.get("middlename"), 128),
        "last_name": last_name,
        "alt_name": alt_name,
        "display_name": display_name,
        "nickname": clean_str(raw.get("custentity_nickname"), 128),
        "professional_title": clean_str(raw.get("custentity_professional_title"), 128),
        "title": clean_str(raw.get("title"), 128),
        "ui_id_number": int(raw["custentity_ui_id_number"]) if raw.get("custentity_ui_id_number") is not None else None,
        "license_notes": clean_str(raw.get("custentity_license_notes")),
        "email": clean_str(raw.get("email"), 255),
        "alt_email": clean_str(raw.get("altemail"), 255),
        "bad_email_address": parse_ns_bool(raw.get("custentity_bad_email_address"), False),
        "unsubscribed_email": parse_ns_bool(raw.get("custentity_unsubscribed_email"), False),
        "phone": clean_str(raw.get("phone"), 64),
        "mobile_phone": clean_str(raw.get("mobilephone"), 64),
        "home_phone": clean_str(raw.get("homephone"), 64),
        "alt_phone": clean_str(raw.get("altphone"), 64),
        "fax": clean_str(raw.get("fax"), 64),
        "website": clean_str(raw.get("custentity_website") or raw.get("website"), 255),
        "url": clean_str(raw.get("url"), 255),
        "currency_code": currency,
        "balance": parse_decimal(raw.get("balance") if raw.get("balance") is not None else raw.get("balancesearch")),
        "overdue_balance": overdue,
        "past_due_balance": overdue,
        "is_inactive": parse_ns_bool(raw.get("isinactive"), False),
        "entity_status": clean_str(raw.get("entitystatus"), 64),
        "stage": clean_str(raw.get("stage"), 32),
        "category_id": int(raw["category"]) if raw.get("category") is not None else None,
        "subsidiary_id": int(raw["subsidiary"]) if raw.get("subsidiary") is not None else None,
        "parent_customer_id": int(raw["parent"]) if raw.get("parent") is not None else None,
        "top_level_parent_id": int(raw["toplevelparent"]) if raw.get("toplevelparent") is not None else None,
        "birth_date": birth_dt.date() if birth_dt else None,
        "graduation_date": grad_dt.date() if grad_dt else None,
        "bad_address": parse_ns_bool(raw.get("custentity_bad_address"), False),
        "no_postal_promotions": parse_ns_bool(raw.get("custentity_no_postal_promotions"), False),
        "iahp_expiry_date": iahp_exp_dt.date() if iahp_exp_dt else None,
        "iahp_auto_renew": parse_ns_bool(raw.get("custentity_iahe_iahp_auto_renew"), False),
        "name_source": clean_str(raw.get("custentity_name_source"), 255),
        "curriculum_removal": clean_str(raw.get("custentity_curriculum_removal")),
        "seminar_location_preference": clean_str(raw.get("custentity_seminar_location_preference")),
        "comments": clean_str(raw.get("comments")),
        "date_lead": parse_ns_datetime(raw.get("datelead")),
        "date_prospect": parse_ns_datetime(raw.get("dateprospect")),
        "date_conversion": parse_ns_datetime(raw.get("dateconversion")),
        "date_closed": parse_ns_datetime(raw.get("dateclosed")),
        "source_created_at": parse_ns_datetime(raw.get("datecreated")),
        "source_updated_at": parse_ns_datetime(raw.get("lastmodifieddate")),
        "addresses": normalized_addresses,
    }

    hash_input = {
        k: v
        for k, v in normalized.items()
        if k not in ("source_created_at", "source_updated_at")
    }
    normalized["payload_hash"] = compute_payload_hash(hash_input)
    return normalized
