"""
Field mappings and record transformation functions for NetSuite -> Zoho CRM / Books.
Reads mapping.csv for auditability and implements cleanly commented transforms for every
module in LOAD_ORDER.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config import MAPPING_CSV_PATH, NON_CURRICULUM_CLASS_CODES

# Zoho CRM Layout IDs verified against org 924779996 via ZohoCRM_getLayouts
ACCOUNT_LAYOUT_STANDARD_CUSTOMER = "7422881000000091029"
PRODUCT_LAYOUT_PRODUCTS = "7422881000000091009"
PRODUCT_LAYOUT_SEMINARS = "7422881000003143006"

# NetSuite customer.entitystatus -> Zoho Accounts.Status
NS_ENTITY_STATUS_MAP = {
    13: "Closed Won",
    12: "Closed Lost",
    6: "Lead",
    7: "Prospect",
}

# NetSuite customer.custentity_therapist_status -> Zoho Accounts.Therapist_Level
NS_THERAPIST_LEVEL_MAP = {
    3: "Licensed Therapist / Student",
    2: "Non-Licensed Therapist",
    1: "Layperson",
    4: "Company/Contact/Other",
}

# NetSuite ISO2 country codes -> Zoho Address_information.Billing_Country picklist
COUNTRY_CODE_MAP = {
    "US": "United States",
    "CA": "Canada",
    "GB": "United Kingdom",
    "AU": "Australia",
}

# NetSuite transaction.type -> Zoho Invoices.Status (only valid CRM picklist values)
NS_TX_STATUS_TO_CRM_INVOICE = {
    "CustInvc": "Completed",
    "CashSale": "Completed",
    "Estimate": "Created",
    "CustCred": "Completed",
    "CustRfnd": "Completed",
    "ItemShip": "Delivered",
}


def load_mapping_csv() -> List[Dict[str, str]]:
    """Load Phase 2 mapping.csv rules for inspection/reporting."""
    if not Path(MAPPING_CSV_PATH).exists():
        return []
    with open(MAPPING_CSV_PATH, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _iso_date(val: Any) -> Optional[str]:
    """Normalize NetSuite date/datetime into YYYY-MM-DD for Zoho Date fields."""
    if val is None or val == "":
        return None
    if isinstance(val, dt.datetime):
        return val.date().isoformat()
    if isinstance(val, dt.date):
        return val.isoformat()
    s = str(val).strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return s[:10]
    for fmt in ("%m/%d/%Y", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(s[:19], fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _clean_str(val: Any, max_len: Optional[int] = None) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    if max_len and len(s) > max_len:
        return s[:max_len]
    return s


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, (dt.date, dt.datetime)):
        return obj.isoformat()
    if hasattr(obj, "__float__") and not isinstance(obj, (int, float, bool)):
        return float(obj)
    return obj


def _extract_class_code_prefix(itemid: str, displayname: str) -> Optional[str]:
    """
    Extract workshop Class Code prefix from NetSuite itemid (e.g. 'CS1 12.04-07.25 ORL' -> 'CS1').
    Returns None for non-workshop items.
    """
    text = (itemid or "").strip()
    if not text:
        return None
    # Typical seminar itemid pattern: "<CODE> MM.DD-DD.YY <CITY>"
    m = re.match(r"^([A-Z0-9/+_-]+)\s+\d{2}\.\d{2}", text)
    if m:
        return m.group(1)
    return None


def _parse_seminar_dates_from_itemid(itemid: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Fallback parser for NetSuite seminar itemid when custitem_seminar_start_date is null.
    Supports 'CODE MM.DD-DD.YY CITY' (e.g. 'CCPB1 04.08-11.27 CHA' -> 2027-04-08, 2027-04-11)
    and 'CODE MM.DD-MM.DD.YY CITY' (e.g. 'CS2 03.29-04.01.26 ASHE' -> 2026-03-29, 2026-04-01).
    """
    text = (itemid or "").strip()
    m_cross = re.search(r"\b(\d{2})\.(\d{2})-(\d{2})\.(\d{2})\.(\d{2})\b", text)
    if m_cross:
        sm, sd, em, ed, yy = m_cross.groups()
        year = 2000 + int(yy)
        return f"{year}-{sm}-{sd}", f"{year}-{em}-{ed}"
    m_same = re.search(r"\b(\d{2})\.(\d{2})-(\d{2})\.(\d{2})\b", text)
    if m_same:
        sm, sd, ed, yy = m_same.groups()
        year = 2000 + int(yy)
        return f"{year}-{sm}-{sd}", f"{year}-{sm}-{ed}"
    return None, None


def transform_product(
    ns_item: Dict[str, Any],
    class_code_map: Dict[str, str],
) -> Dict[str, Any]:
    """
    Transform a NetSuite `item` row into a Zoho CRM `Products` payload.
    Seminars (workshop instances with startdate/enddate or workshop class code) use the
    `Seminars` layout; other goods/fees/kits use the `Products` layout.
    """
    item_id = int(ns_item["id"])
    itemid = _clean_str(ns_item.get("itemid")) or f"NS-ITEM-{item_id}"
    displayname = _clean_str(ns_item.get("displayname")) or _clean_str(ns_item.get("salesdescription")) or itemid
    start_date = _iso_date(ns_item.get("custitem_seminar_start_date") or ns_item.get("startdate"))
    end_date = _iso_date(ns_item.get("custitem_seminar_end_date") or ns_item.get("enddate"))
    if not start_date:
        parsed_sd, parsed_ed = _parse_seminar_dates_from_itemid(itemid)
        start_date = start_date or parsed_sd
        end_date = end_date or parsed_ed
    code_prefix = _extract_class_code_prefix(itemid, displayname)
    class_code_crm_id = class_code_map.get(code_prefix) if code_prefix else None

    is_seminar = bool(start_date or end_date or class_code_crm_id)
    payload: Dict[str, Any] = {
        "Layout": {"id": PRODUCT_LAYOUT_SEMINARS if is_seminar else PRODUCT_LAYOUT_PRODUCTS},
        "Product_Name": displayname[:255],
        "Product_Code": itemid[:100],
        "Internal_ID": item_id,
        "Product_Active": ns_item.get("isinactive") != "T",
        "Description": _clean_str(ns_item.get("salesdescription") or ns_item.get("description")),
    }
    if not is_seminar:
        # Product_Category is mandatory on the standard `Products` layout
        payload["Product_Category"] = "Core-Paks" if "PAK" in itemid.upper() else "Hardware"
    if start_date:
        payload["Start_Date"] = start_date
    if end_date:
        payload["End_Date"] = end_date
    if class_code_crm_id:
        payload["Class_Type1"] = class_code_crm_id
    price = ns_item.get("baseprice") or ns_item.get("rate") or ns_item.get("cost")
    if price is not None:
        try:
            payload["Unit_Price"] = round(float(price), 2)
        except (TypeError, ValueError):
            pass
    return {k: v for k, v in payload.items() if v is not None}


def transform_account(
    cust: Dict[str, Any],
    addresses: List[Dict[str, Any]],
    licenses: List[Dict[str, Any]],
    ta_class_code_ids: List[str],
    subscriptions: List[Dict[str, Any]],
    course_available_ids: List[int],
    course_prospect_ids: List[int],
) -> Tuple[Dict[str, Any], List[str]]:
    """
    Transform NetSuite `customer` + addressbook + license into Zoho CRM `Accounts`.
    Follows User Decisions #1, #2, #7, #8 and packs all unmapped fields into NS_Raw_JSON.
    Returns (payload, warnings).
    """
    warnings: List[str] = []
    ns_id = str(cust["id"])
    entity_id = _clean_str(cust.get("entityid")) or ns_id

    # Decision #2: Account_Name matches NetSuite entitytitle verbatim ("432171 Shoshanah Blaiss")
    account_name = _clean_str(cust.get("entitytitle")) or f"{entity_id} {_clean_str(cust.get('firstname')) or ''} {_clean_str(cust.get('lastname')) or ''}".strip()

    is_person = cust.get("isperson") == "T"
    therapist_level = NS_THERAPIST_LEVEL_MAP.get(cust.get("custentity_therapist_status"), "Licensed Therapist / Student")
    status_val = NS_ENTITY_STATUS_MAP.get(cust.get("entitystatus"), "Closed Won")

    # Pick default billing / shipping address from NetSuite customeraddressbook
    default_bill = next((a for a in addresses if a.get("defaultbilling") == "T"), addresses[0] if addresses else None)
    default_ship = next((a for a in addresses if a.get("defaultshipping") == "T"), default_bill)

    # Address_information subform rows
    addr_subform: List[Dict[str, Any]] = []
    for a in addresses:
        country_code = _clean_str(a.get("country")) or "US"
        country_name = COUNTRY_CODE_MAP.get(country_code, "United States")
        raw_label = _clean_str(a.get("label")) or ""
        # Address_information.Label only accepts IAHE; IAHP; Residential
        crm_label = raw_label if raw_label in ("IAHE", "IAHP", "Residential") else "Residential"
        if raw_label and raw_label not in ("IAHE", "IAHP", "Residential"):
            warnings.append(f"Address label '{raw_label}' mapped to 'Residential' (add '{raw_label}' to Address_information.Label picklist if needed).")
        row = {
            "Billing_Address_1": _clean_str(a.get("addr1")),
            "Billing_Address_2": _clean_str(a.get("addr2")),
            "Billing_City": _clean_str(a.get("city")),
            "IAHP_State_Province1": _clean_str(a.get("state")),
            "Billing_Zip": _clean_str(a.get("zip")),
            "Billing_Country_Code": country_code,
            "Billing_Country": country_name,
            "Label": crm_label,
        }
        addr_subform.append({k: v for k, v in row.items() if v is not None})

    # License_Information subform rows
    lic_subform: List[Dict[str, Any]] = []
    for lic in licenses:
        row = {
            "State": _clean_str(lic.get("_state_code")),
            "License_Number": _clean_str(lic.get("custrecord_gs_license_number")),
            "Expiry_Date": _iso_date(lic.get("custrecord_gs_expiry_date")),
            "Professional_Category": _clean_str(lic.get("_prof_category_name")),
            "License_Notes": _clean_str(lic.get("custrecord_gs_license_notes")),
        }
        lic_subform.append({k: v for k, v in row.items() if v is not None})

    # Check picklist mismatches noted in Phase 2 (Decision #8: log clearly for user)
    if cust.get("shippingcarrier"):
        warnings.append(
            f"Accounts.rd_Party_Shipping_Carrier: NetSuite value '{cust.get('shippingcarrier')}' is not in Zoho picklist [FedEx, UPS, USPS]; archived in NS_Raw_JSON."
        )
    if cust.get("globalsubscriptionstatus") is not None:
        warnings.append(
            f"Accounts.Global_Subscription_Status: NetSuite value '{cust.get('globalsubscriptionstatus')}' does not match Zoho placeholder picklist [Option 1, Option 2]; archived in NS_Raw_JSON."
        )

    # Archive all unmapped / extra fields in NS_Raw_JSON (Rule #5)
    raw_bundle = {
        "ns_customer_id": ns_id,
        "entityid": entity_id,
        "customer_unmapped": {
            k: _json_safe(v)
            for k, v in cust.items()
            if v is not None and v != ""
        },
        "subscriptions": [
            {k: _json_safe(v) for k, v in s.items() if v is not None}
            for s in subscriptions
        ],
        "map_course_available_ids": course_available_ids,
        "map_course_prospect_ids": course_prospect_ids,
    }

    payload: Dict[str, Any] = {
        "Layout": {"id": ACCOUNT_LAYOUT_STANDARD_CUSTOMER},
        "Account_Name": account_name,
        # Decision #1: Net_Suite_ID is the designated unique NetSuite key
        "Net_Suite_ID": ns_id,
        "Internal_ID": ns_id,
        "NS_Internal_ID": ns_id,
        "Customer_ID": entity_id,
        "Type": "Individual" if is_person else "Company",
        "Therapist_Level": therapist_level,
        "Status2": status_val,
        "First_Name": _clean_str(cust.get("firstname")),
        "Middle_Name": _clean_str(cust.get("middlename")),
        "Books_Last_Name": _clean_str(cust.get("lastname")),
        "Nickname": _clean_str(cust.get("custentity_nickname")),
        "Email": _clean_str(cust.get("email")),
        "Phone": _clean_str(cust.get("phone")),
        "Mobile_Phone": _clean_str(cust.get("mobilephone")),
        "Home_Phone1": _clean_str(cust.get("homephone")),
        "Fax": _clean_str(cust.get("fax")),
        "Website": _clean_str(cust.get("url")),
        "Company": _clean_str(cust.get("companyname")),
        "Pronoun": _clean_str(cust.get("custentity_pronoun")),
        "Show_Netsuite": True,
        "Qualified_to_TA": [{"Qualified_to_TA": {"id": cid}} for cid in ta_class_code_ids] if ta_class_code_ids else None,
        "Address_information": addr_subform if addr_subform else None,
        "License_Information": lic_subform if lic_subform else None,
        "NS_Raw_JSON": json.dumps(raw_bundle, ensure_ascii=False),
    }

    if default_bill:
        payload["Billing_Address_1"] = _clean_str(default_bill.get("addr1"))
        payload["Billing_Address_2"] = _clean_str(default_bill.get("addr2"))
        payload["Billing_City1"] = _clean_str(default_bill.get("city"))
        payload["Billing_State_Province1"] = _clean_str(default_bill.get("state"))
        payload["Billing_Zip2"] = _clean_str(default_bill.get("zip"))
        payload["Country"] = COUNTRY_CODE_MAP.get(
            _clean_str(default_bill.get("country")) or "US", "United States"
        )
    if default_ship:
        payload["Shipping_Address1"] = _clean_str(default_ship.get("addr1"))
        payload["Shipping_Adress_2"] = _clean_str(default_ship.get("addr2"))
        payload["Shipping_City1"] = _clean_str(default_ship.get("city"))
        payload["Shipping_State_Province"] = _clean_str(default_ship.get("state"))
        payload["Shipping_Zip"] = _clean_str(default_ship.get("zip"))
        payload["Shipping_Country1"] = COUNTRY_CODE_MAP.get(
            _clean_str(default_ship.get("country")) or "US", "United States"
        )

    return {k: v for k, v in payload.items() if v is not None}, warnings


def _build_item_lines(
    lines: List[Dict[str, Any]],
    product_id_map: Dict[int, str],
    items_by_id: Dict[int, Dict[str, Any]],
    for_invoice: bool,
) -> List[Dict[str, Any]]:
    """
    Convert NetSuite transactionline rows into Zoho Ordered_Items or Invoiced_Items subform rows.
    Filters out Tax/Discount/COGS/zero-item header lines and flips negative NetSuite revenue signs.
    """
    out: List[Dict[str, Any]] = []
    for ln in lines:
        item_raw = ln.get("item")
        if item_raw is None:
            continue
        try:
            item_id = int(item_raw)
        except (TypeError, ValueError):
            continue
        if item_id <= 0 or item_id not in product_id_map:
            continue
        # Skip Cost of Sales lines on CashSale/Invoice (they mirror item cost, not customer line)
        if ln.get("iscogs") == "T":
            continue

        qty = abs(float(ln.get("quantity") or 1)) or 1.0
        amt = ln.get("foreignamount")
        if amt is None:
            amt = ln.get("netamount")
        rate = ln.get("rate")
        if rate is not None and float(rate) != 0:
            unit_price = abs(float(rate))
        elif amt is not None:
            unit_price = round(abs(float(amt)) / qty, 2)
        else:
            unit_price = 0.0

        ns_item = items_by_id.get(item_id, {})
        if for_invoice:
            row: Dict[str, Any] = {
                "Product_Name": product_id_map[item_id],
                "List_Price": unit_price,
                "Description": _clean_str(ln.get("memo") or ns_item.get("displayname")),
            }
            sd = _iso_date(ns_item.get("custitem_seminar_start_date") or ns_item.get("startdate"))
            ed = _iso_date(ns_item.get("custitem_seminar_end_date") or ns_item.get("enddate"))
            if sd:
                row["Start_Date"] = sd
            if ed:
                row["End_Date"] = ed
            code = _extract_class_code_prefix(str(ns_item.get("itemid") or ""), "")
            if code:
                row["Seminar_Class_Code"] = code
        else:
            row = {
                "Product_Name": product_id_map[item_id],
                "Quantity": qty,
                "List_Price": unit_price,
            }
        out.append({k: v for k, v in row.items() if v is not None})
    return out


def transform_sales_order(
    tx: Dict[str, Any],
    lines: List[Dict[str, Any]],
    account_id: str,
    entity_id: str,
    product_id_map: Dict[int, str],
    items_by_id: Dict[int, Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Transform a NetSuite `SalesOrd` transaction into Zoho CRM `Sales_Orders`."""
    ordered_items = _build_item_lines(lines, product_id_map, items_by_id, for_invoice=False)
    if not ordered_items:
        return None
    tranid = _clean_str(tx.get("tranid")) or str(tx["id"])
    status_code = _clean_str(tx.get("status")) or ""
    crm_status = "Cancelled" if status_code in ("C", "H") else ("Delivered" if status_code == "G" else "Created")

    payload: Dict[str, Any] = {
        "Subject": f"{entity_id} - SO #{tranid}",
        "Account_Name": account_id,
        "NetSuite_ID": str(tx["id"]),
        "Migrated_From_NetSuite": True,
        "Status": crm_status,
        "Due_Date": _iso_date(tx.get("trandate")),
        "Description": _clean_str(tx.get("memo")),
        "Ordered_Items": ordered_items,
        "NS_Internal_ID": str(tx["id"]),
    }
    return {k: v for k, v in payload.items() if v is not None}


def transform_invoice(
    tx: Dict[str, Any],
    lines: List[Dict[str, Any]],
    account_id: str,
    entity_id: str,
    product_id_map: Dict[int, str],
    items_by_id: Dict[int, Dict[str, Any]],
    so_id_map: Dict[str, str],
) -> Optional[Dict[str, Any]]:
    """
    Transform a NetSuite financial transaction (`CustInvc`, `CashSale`, `Estimate`,
    `CustCred`, `CustRfnd`, `ItemShip`) into Zoho CRM `Invoices` (Class Registrations).
    Note: `CustPymt` are payments applied to invoices and are migrated in Zoho Books
    (or logged if CRM-only, since CRM Invoices has no separate Payment module).
    """
    invoiced_items = _build_item_lines(lines, product_id_map, items_by_id, for_invoice=True)
    if not invoiced_items:
        return None

    tx_type = str(tx.get("type") or "")
    tranid = _clean_str(tx.get("tranid")) or str(tx["id"])
    tx_status = _clean_str(tx.get("status")) or ""

    # Map status cleanly to valid CRM Invoices.Status picklist
    if tx_type == "Estimate" and tx_status == "V":
        crm_status = "Void"
    else:
        crm_status = NS_TX_STATUS_TO_CRM_INVOICE.get(tx_type, "Completed")

    # Payment_Status only accepts "Fully Paid" or "Partially Paid"
    amt_rem = float(tx.get("foreignamountunpaid") or 0)
    pay_status = "Fully Paid" if amt_rem == 0 else "Partially Paid"

    # Link to Sales_Order if createdfrom matches
    created_from = str(tx.get("createdfrom")) if tx.get("createdfrom") else None
    crm_so_id = so_id_map.get(created_from) if created_from else None

    payload: Dict[str, Any] = {
        "Subject": f"{entity_id} - {tx_type} #{tranid}",
        "Account_Name": account_id,
        "Status": crm_status,
        "Payment_Status": pay_status,
        "Invoice_Date": _iso_date(tx.get("trandate")),
        "Due_Date": _iso_date(tx.get("duedate") or tx.get("trandate")),
        # Mandatory on CRM Invoices layout
        "How_Did_You_Hear_About_Us": _clean_str(tx.get("custbody_how_did_you_hear")) or "NetSuite Migration",
        # Store NetSuite tx ID in Books_Invoice_ID for COQL idempotency when NS_Internal_ID is absent
        "Books_Invoice_ID": f"NS-{tx['id']}",
        "Description": f"NetSuite {tx_type} #{tranid} (ID {tx['id']}, Status {tx_status})"
        + (f" | {tx.get('memo')}" if tx.get("memo") else ""),
        "Invoiced_Items": invoiced_items,
        "NS_Internal_ID": str(tx["id"]),
    }
    if crm_so_id:
        payload["Sales_Order"] = crm_so_id
    return {k: v for k, v in payload.items() if v is not None}


def derive_classes_and_registrations(
    txs: List[Dict[str, Any]],
    lines_by_tx: Dict[int, List[Dict[str, Any]]],
    items_by_id: Dict[int, Dict[str, Any]],
    class_code_map: Dict[str, str],
    product_id_map: Dict[int, str],
    invoice_id_map: Dict[str, str],
    account_id: str,
    entity_id: str,
    today: Optional[dt.date] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Derive `Classes_Taken` (past/completed seminars) and `Future_Class_Registration`
    (upcoming seminars) from NetSuite CustInvc/CashSale/SalesOrd workshop lines.
    Populates BOTH `Class` (Products lookup), `Class_Code` (Class_Codes lookup),
    and `Registered_Class` / `Invoice` (Invoices lookup) per Decision #6.
    """
    ref_today = today or dt.date.today()
    classes_taken: List[Dict[str, Any]] = []
    future_regs: List[Dict[str, Any]] = []
    seen_item_ids: set[int] = set()

    for tx in txs:
        tx_type = str(tx.get("type") or "")
        if tx_type not in ("CustInvc", "CashSale", "SalesOrd"):
            continue
        if tx.get("status") == "V":
            continue
        tx_id = int(tx["id"])
        reg_date = _iso_date(tx.get("trandate"))
        crm_inv_id = invoice_id_map.get(str(tx_id))

        for ln in lines_by_tx.get(tx_id, []):
            item_raw = ln.get("item")
            if item_raw is None:
                continue
            item_id = int(item_raw)
            if item_id <= 0 or item_id in seen_item_ids:
                continue
            ns_item = items_by_id.get(item_id, {})
            itemid = str(ns_item.get("itemid") or "")
            displayname = str(ns_item.get("displayname") or "")
            code = _extract_class_code_prefix(itemid, displayname)
            if not code or code in NON_CURRICULUM_CLASS_CODES:
                continue
            if code not in class_code_map:
                continue

            seen_item_ids.add(item_id)
            start_s = _iso_date(ns_item.get("custitem_seminar_start_date") or ns_item.get("startdate"))
            end_s = _iso_date(ns_item.get("custitem_seminar_end_date") or ns_item.get("enddate"))
            if not start_s:
                parsed_sd, parsed_ed = _parse_seminar_dates_from_itemid(itemid)
                start_s = start_s or parsed_sd
                end_s = end_s or parsed_ed
            start_d = dt.date.fromisoformat(start_s) if start_s else None

            crm_prod_id = product_id_map.get(item_id)
            crm_code_id = class_code_map[code]

            if start_d and start_d >= ref_today:
                rec: Dict[str, Any] = {
                    "Name": f"{entity_id} - {code} {start_s}",
                    "People": account_id,
                    "Class": crm_prod_id,
                    "Class_Code": crm_code_id,
                    "Class_Start_Date": start_s,
                    "Registration_Date": reg_date,
                    "Invoice": crm_inv_id,
                }
                future_regs.append({k: v for k, v in rec.items() if v is not None})
            else:
                rec = {
                    "Name": f"{entity_id} - {code} Completed",
                    "Customer": account_id,
                    "Class": crm_prod_id,
                    "Class_Code": crm_code_id,
                    "Registered_Class": crm_inv_id,
                    "Registration_Date": reg_date,
                    "Completed_Date": end_s or start_s or reg_date,
                    "Status": "Completed",
                    "Internal_ID": str(item_id),
                    "NetSuite_ID": f"{tx_id}-{item_id}",
                }
                classes_taken.append({k: v for k, v in rec.items() if v is not None})

    return classes_taken, future_regs


def transform_notes(notes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Transform NetSuite `CustomerNote` rows into Zoho CRM `Notes` with dedupe marker."""
    out: List[Dict[str, Any]] = []
    for n in notes:
        nid = n["id"]
        title = _clean_str(n.get("title")) or f"NetSuite Note #{nid}"
        body_parts = [
            _clean_str(n.get("note")) or "",
            f"\n---\nAuthor: {n.get('_author_name') or n.get('author')} | Date: {_iso_date(n.get('notedate'))} | Type: {n.get('_note_type_name') or n.get('notetype')}",
            f"[NS_Note_ID:{nid}]",
        ]
        out.append(
            {
                "_ns_note_id": nid,
                "Note_Title": title[:255],
                "Note_Content": "\n".join(p for p in body_parts if p),
            }
        )
    return out


def transform_triggered_emails(
    messages: List[Dict[str, Any]],
    account_id: str,
    entity_id: str,
    invoice_id_map: Dict[str, str],
) -> List[Dict[str, Any]]:
    """Transform NetSuite `message` rows into Zoho CRM `Triggered_Emails`."""
    out: List[Dict[str, Any]] = []
    for m in messages:
        mid = m["id"]
        subj = _clean_str(m.get("subject")) or f"Email #{mid}"
        body = _clean_str(m.get("message")) or ""
        sent_date = _iso_date(m.get("messagedate"))
        tx_id = str(m.get("transaction")) if m.get("transaction") else None
        rec: Dict[str, Any] = {
            "Name": f"{entity_id} - {subj}"[:120],
            "People": account_id,
            "Sent_Date": sent_date,
            "Status": "Sent",
            "Template": subj[:255],
            "Invoice": invoice_id_map.get(tx_id) if tx_id else None,
            "NS_Internal_ID": str(mid),
        }
        out.append({k: v for k, v in rec.items() if v is not None})
    return out
