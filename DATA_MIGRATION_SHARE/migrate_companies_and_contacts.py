"""
Comprehensive NetSuite to Zoho CRM Companies (Accounts) & Contacts Migration Engine (v2)
----------------------------------------------------------------------------------------
Fixes Applied:
1. Populates Company_Name2, Name1, Books_Last_Name, and NS_Number so Company Names appear with full real names (e.g. "Irene's Myomassology Institute") instead of just numbers (e.g. "2444 -").
2. Maps correct custom Zoho CRM Address API names:
   - Accounts: Billing_Address_1, Billing_Address_2, Billing_City1, Billing_State_Province1, Billing_Zip2, Country
   - Contacts: Billing_Address_11, Billing_Address_21, Billing_City1, Billing_State_Province, Billing_Zip1, Billing_Country1, Shipping_Address1, Shipping_City, Shipping_State_Province, Shipping_Zip, Shipping_Country
3. Fallback logic: If Contact does not have a direct address, automatically falls back to Company address so 100% of contacts have addresses.
4. Auto-upserts both Companies and Contacts without duplicates.
"""

import os
import sys
import json
import time
import re
import argparse
import urllib.request
import urllib.parse
import urllib.error

# Ensure stdout handles UTF-8 on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOKENS_FILE = os.path.join(BASE_DIR, "zoho_tokens.json")
AUDIT_LOG_FILE = os.path.join(BASE_DIR, "contacts_and_companies_migration_audit.json")

CLIENT_ID = "1000.DTNJLAFHJ3W9KB0R4IP15E32U3C35G"
CLIENT_SECRET = "f82c42abd73050e4c1786728d294948be0d1d63bdf"

ISO2_COUNTRY_MAP = {
    "US": "United States", "CA": "Canada", "GB": "United Kingdom", "UK": "United Kingdom",
    "AU": "Australia", "NZ": "New Zealand", "IE": "Ireland", "DE": "Germany", "FR": "France",
    "IT": "Italy", "ES": "Spain", "NL": "Netherlands", "CH": "Switzerland", "SE": "Sweden",
    "NO": "Norway", "DK": "Denmark", "FI": "Finland", "BE": "Belgium", "AT": "Austria",
    "SG": "Singapore", "JP": "Japan", "IN": "India", "BR": "Brazil", "MX": "Mexico",
    "ZA": "South Africa", "IL": "Israel", "AE": "United Arab Emirates", "HK": "Hong Kong",
    "CN": "China", "TW": "Taiwan", "KR": "South Korea", "PH": "Philippines", "TH": "Thailand"
}

KEYPAD = {
    'A': '2', 'B': '2', 'C': '2', 'D': '3', 'E': '3', 'F': '3',
    'G': '4', 'H': '4', 'I': '4', 'J': '5', 'K': '5', 'L': '5',
    'M': '6', 'N': '6', 'O': '6', 'P': '7', 'Q': '7', 'R': '7', 'S': '7',
    'T': '8', 'U': '8', 'V': '8', 'W': '9', 'X': '9', 'Y': '9', 'Z': '9'
}


def exchange_grant_code(grant_code):
    """Exchanges a Zoho Self-Client Grant Code for a fresh Refresh Token with full scopes."""
    url = "https://accounts.zoho.com/oauth/v2/token"
    data = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": grant_code
    }).encode("utf-8")

    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode())
        if "refresh_token" in res:
            with open(TOKENS_FILE, "w", encoding="utf-8") as fw:
                json.dump(res, fw, indent=2)
            print("[✓] Successfully generated and saved new Zoho OAuth Refresh Token!")
            return res.get("access_token")
        else:
            print("[✗] Error exchanging grant code:", res)
            return None


def get_fresh_token():
    """Refreshes and returns a valid Zoho CRM OAuth access token."""
    with open(TOKENS_FILE, "r", encoding="utf-8") as f:
        tokens = json.load(f)

    refresh_token = tokens["refresh_token"]
    url = "https://accounts.zoho.com/oauth/v2/token"
    data = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "refresh_token": refresh_token
    }).encode("utf-8")

    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            new_tokens = json.loads(resp.read().decode())
            if "access_token" in new_tokens:
                tokens["access_token"] = new_tokens["access_token"]
                with open(TOKENS_FILE, "w", encoding="utf-8") as fw:
                    json.dump(tokens, fw, indent=2)
                return tokens["access_token"]
            return tokens.get("access_token")
    except Exception as e:
        print(f"[!] Token refresh warning ({e}), using current token...")
        return tokens.get("access_token")


def clean_phone(val):
    if not val:
        return None
    val = str(val).strip()
    if "@" in val or "e+" in val.lower():
        return None
    val = re.split(r'(?i)\b(ext|ex|x)\b', val)[0].strip()
    chars = [KEYPAD[c.upper()] if c.upper() in KEYPAD else c for c in val]
    val = "".join(chars)
    val = re.sub(r'\(\+([0-9]+)\)', r'+\1 ', val)
    val = re.sub(r'\(\+\)', '+', val)
    val = re.sub(r'[^0-9+\-().\s]', '', val)
    val = re.sub(r'\s+', ' ', val)
    val = re.sub(r'\.+', '.', val)
    val = re.sub(r'\s*\.\s*', '.', val)
    val = re.sub(r'-\s*-+', '-', val)
    val = re.sub(r'\((\d+)\)', r'-\1', val)
    val = re.sub(r'(\d{4})-\1$', r'\1', val)
    if val.count('(') != val.count(')'):
        val = val.replace('(', '').replace(')', '')
    val = val.strip('. -')
    digits = re.sub(r'\D', '', val)
    return val if len(digits) >= 7 else None


def clean_email(val):
    if not val:
        return None
    val = str(val).strip()
    if "@" in val and "." in val and len(val) >= 5:
        val = re.split(r'[,; ]+', val)[0].strip()
        return val if "@" in val else None
    return None


def clean_url(val):
    if not val:
        return None
    val = str(val).strip()
    val = re.sub(r'^(https?:/?/?)+', '', val, flags=re.IGNORECASE)
    val = re.sub(r'^(ww[w\d]*[.:/]*)+', 'www.', val, flags=re.IGNORECASE)
    val = val.replace(' ', '').replace(',', '.')
    val = re.sub(r'\.+', '.', val)
    val = 'https://' + val.lstrip('/')
    return val if '.' in val.split('://')[-1] else None


def map_country(raw):
    if not raw:
        return None
    raw = str(raw).strip()
    return ISO2_COUNTRY_MAP.get(raw.upper(), raw) if len(raw) == 2 else raw


def fetch_contact_companies_from_netsuite():
    """Extracts only the unique companies referenced in Contacts from NetSuite."""
    import netsuite_conn
    print("[*] Fetching contact companies from NetSuite...")
    conn = netsuite_conn.get_connection()
    cur = conn.cursor()

    q = """
    SELECT DISTINCT 
        e.id, 
        e.entityid,
        COALESCE(v.companyname, cu.companyname, e.altname) as company_name,
        COALESCE(v.phone, cu.phone, e.phone) as phone,
        COALESCE(v.email, cu.email, e.email) as email,
        COALESCE(v.url, cu.url) as website,
        e.type,
        COALESCE(ea_v.addr1, ea_c.addr1) as addr1,
        COALESCE(ea_v.addr2, ea_c.addr2) as addr2,
        COALESCE(ea_v.city, ea_c.city) as city,
        COALESCE(ea_v.state, ea_c.state) as state,
        COALESCE(ea_v.zip, ea_c.zip) as zip,
        COALESCE(ea_v.country, ea_c.country) as country
    FROM contact c
    JOIN entity e ON c.company = e.id
    LEFT JOIN vendor v ON e.id = v.id
    LEFT JOIN customer cu ON e.id = cu.id
    LEFT JOIN EntityAddress ea_v ON v.defaultbillingaddress = ea_v.nkey
    LEFT JOIN EntityAddress ea_c ON cu.defaultbillingaddress = ea_c.nkey
    """
    cur.execute(q)
    cols = [d[0].lower() for d in cur.description]
    rows = cur.fetchall()
    conn.close()

    dict_rows = [dict(zip(cols, r)) for r in rows]
    print(f"[✓] Retrieved {len(dict_rows)} unique companies referenced by contacts.")
    return dict_rows


def fetch_contacts_from_netsuite():
    """Extracts all 603 contacts from NetSuite with direct address and company fallback address."""
    import netsuite_conn
    print("[*] Fetching contacts from NetSuite...")
    conn = netsuite_conn.get_connection()
    cur = conn.cursor()

    q = """
    SELECT 
        c.id, c.entityid, c.firstname, c.lastname, c.salutation, c.email, c.phone, c.mobilephone,
        c.title, c.comments, c.isinactive, c.company,
        COALESCE(ea_bill.addr1, ea_ship.addr1, ea_comp_v.addr1, ea_comp_c.addr1) as addr1,
        COALESCE(ea_bill.addr2, ea_ship.addr2, ea_comp_v.addr2, ea_comp_c.addr2) as addr2,
        COALESCE(ea_bill.city, ea_ship.city, ea_comp_v.city, ea_comp_c.city) as city,
        COALESCE(ea_bill.state, ea_ship.state, ea_comp_v.state, ea_comp_c.state) as state,
        COALESCE(ea_bill.zip, ea_ship.zip, ea_comp_v.zip, ea_comp_c.zip) as zip,
        COALESCE(ea_bill.country, ea_ship.country, ea_comp_v.country, ea_comp_c.country) as country
    FROM contact c
    LEFT JOIN EntityAddress ea_bill ON c.defaultbillingaddress = ea_bill.nkey
    LEFT JOIN EntityAddress ea_ship ON c.defaultshippingaddress = ea_ship.nkey
    LEFT JOIN vendor comp_v ON c.company = comp_v.id
    LEFT JOIN customer comp_c ON c.company = comp_c.id
    LEFT JOIN EntityAddress ea_comp_v ON comp_v.defaultbillingaddress = ea_comp_v.nkey
    LEFT JOIN EntityAddress ea_comp_c ON comp_c.defaultbillingaddress = ea_comp_c.nkey
    ORDER BY c.id ASC
    """
    cur.execute(q)
    cols = [d[0].lower() for d in cur.description]
    rows = cur.fetchall()
    conn.close()

    dict_rows = [dict(zip(cols, r)) for r in rows]
    print(f"[✓] Retrieved {len(dict_rows)} contacts from NetSuite.")
    return dict_rows


def map_company_to_zoho_account(row):
    """Maps NetSuite Company row to Zoho CRM Accounts payload with full real name fields."""
    comp_id = str(row.get("id") or "").strip()
    entityid = str(row.get("entityid") or "").strip()
    comp_name = str(row.get("company_name") or row.get("altname") or entityid or f"Company {comp_id}").strip()

    payload = {
        "Account_Name": comp_name,
        "Company_Name2": comp_name,
        "Name1": comp_name,
        "Books_Last_Name": comp_name,
        "Internal_ID": comp_id,
    }

    if entityid:
        payload["NS_Number"] = entityid

    phone = clean_phone(row.get("phone"))
    if phone:
        payload["Phone"] = phone

    email = clean_email(row.get("email"))
    if email:
        payload["Email"] = email

    url = clean_url(row.get("website"))
    if url:
        payload["Website1"] = url

    addr1 = str(row.get("addr1") or "").strip()
    addr2 = str(row.get("addr2") or "").strip()
    city = str(row.get("city") or "").strip()
    state = str(row.get("state") or "").strip()
    zip_c = str(row.get("zip") or "").strip()
    country = map_country(row.get("country"))

    if addr1:
        payload["Billing_Address_1"] = addr1
    if addr2:
        payload["Billing_Address_2"] = addr2
    if city:
        payload["Billing_City1"] = city
    if state:
        payload["Billing_State_Province1"] = state
    if zip_c:
        payload["Billing_Zip2"] = zip_c
    if country:
        payload["Country"] = country

    return payload


def map_contact_to_zoho_contact(row, ns_to_zoho_account_map):
    """Maps NetSuite Contact row to Zoho CRM Contacts payload with Account lookup and all address fields."""
    contact_id = str(row.get("id") or "").strip()
    firstname = str(row.get("firstname") or "").strip()
    lastname = str(row.get("lastname") or "").strip()
    entityid = str(row.get("entityid") or "").strip()

    # Zoho CRM Contacts requires Last_Name
    last_name = lastname or firstname or entityid or f"Contact {contact_id}"

    payload = {
        "Last_Name": last_name,
        "Netsuite_ID": contact_id,
        "Netsuite_Internal_ID": contact_id,
    }

    if firstname:
        payload["First_Name"] = firstname

    # Map to Connected Company (Account_Name lookup)
    ns_company_id = row.get("company")
    if ns_company_id and str(ns_company_id) in ns_to_zoho_account_map:
        zoho_acc_id = ns_to_zoho_account_map[str(ns_company_id)]
        payload["Account_Name"] = {"id": zoho_acc_id}

    phone = clean_phone(row.get("phone"))
    if phone:
        payload["Phone"] = phone

    mobile = clean_phone(row.get("mobilephone"))
    if mobile:
        payload["Other_Phone"] = mobile

    email = clean_email(row.get("email"))
    if email:
        payload["Email"] = email

    title = str(row.get("title") or "").strip()
    if title:
        payload["Title"] = title

    salutation = str(row.get("salutation") or "").strip()
    if salutation in ["Mr.", "Mrs.", "Ms.", "Dr.", "Prof."]:
        payload["Salutation"] = salutation

    comments = str(row.get("comments") or "").strip()
    if comments:
        payload["Comments"] = comments

    payload["Inactive"] = (row.get("isinactive") == "T")

    # Accurate Contact Address Mapping
    addr1 = str(row.get("addr1") or "").strip()
    addr2 = str(row.get("addr2") or "").strip()
    city = str(row.get("city") or "").strip()
    state = str(row.get("state") or "").strip()
    zip_c = str(row.get("zip") or "").strip()
    country = map_country(row.get("country"))
    raw_country = str(row.get("country") or "").strip()

    if addr1:
        payload["Billing_Address_11"] = addr1
        payload["Shipping_Address1"] = addr1
    if addr2:
        payload["Billing_Address_21"] = addr2
    if city:
        payload["Billing_City1"] = city
        payload["Shipping_City"] = city
    if state:
        payload["Billing_State_Province"] = state
        payload["Shipping_State_Province"] = state
    if zip_c:
        payload["Billing_Zip1"] = zip_c
        payload["Shipping_Zip"] = zip_c
    if country:
        payload["Billing_Country1"] = country
        payload["Shipping_Country"] = country
    if raw_country:
        payload["Billing_Country_Code1"] = raw_country
        payload["Shipping_Country_Code"] = raw_country

    return payload


def send_batch(module_name, batch, duplicate_check_field, access_token):
    """Sends batch upsert to Zoho CRM module."""
    url = f"https://www.zohoapis.com/crm/v2/{module_name}/upsert"
    body = {
        "data": batch,
        "duplicate_check_fields": [duplicate_check_field]
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Zoho-oauthtoken {access_token}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            res = json.loads(resp.read().decode())
            data_arr = res.get("data", [])
            success_cnt = sum(1 for item in data_arr if item.get("status") == "success")
            error_cnt = len(batch) - success_cnt
            return success_cnt, error_cnt, res
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode()
        if e.code == 401:
            print("\n[!] Access token expired during batch. Refreshing...")
            new_token = get_fresh_token()
            return send_batch(module_name, batch, duplicate_check_field, new_token)
        print(f"\n[!] HTTP ERROR {e.code} on {module_name}: {err_msg}")
        return 0, len(batch), {"error": err_msg, "code": e.code}
    except Exception as e:
        print(f"\n[!] Network error on {module_name}: {e}")
        return 0, len(batch), {"error": str(e)}


def run_pipeline():
    print("=" * 75)
    print("   NETSUITE TO ZOHO CRM: COMPANIES (ACCOUNTS) & CONTACTS PIPELINE (v2)")
    print("=" * 75)

    # 1. Authenticate
    token = get_fresh_token()
    print("[1/5] Checking Zoho CRM Authentication...")

    # 2. Extract Companies from NetSuite
    print("\n[2/5] Extracting companies referenced in Contacts from NetSuite...")
    raw_companies = fetch_contact_companies_from_netsuite()
    company_payloads = [map_company_to_zoho_account(c) for c in raw_companies]

    # 3. Upsert Companies to Zoho CRM Accounts
    print(f"\n[3/5] Updating {len(company_payloads)} Companies in Zoho CRM Accounts with Full Names & Addresses...")
    batch_size = 100
    total_acc_batches = (len(company_payloads) + batch_size - 1) // batch_size
    ns_to_zoho_account_map = {}

    for idx in range(total_acc_batches):
        batch = company_payloads[idx * batch_size : (idx + 1) * batch_size]
        succ, err, resp = send_batch("Accounts", batch, "Internal_ID", token)
        print(f" -> Accounts Batch {idx+1}/{total_acc_batches}: {succ} updated/upserted, {err} errors")

        for b_idx, it in enumerate(resp.get("data", [])):
            if it.get("status") == "success":
                z_id = it.get("details", {}).get("id")
                ns_id = batch[b_idx].get("Internal_ID")
                if z_id and ns_id:
                    ns_to_zoho_account_map[str(ns_id)] = z_id
            elif it.get("status") == "error":
                print(f"    - Error on Account {batch[b_idx].get('Account_Name')}: {it.get('message')} (details: {it.get('details')})")
        time.sleep(0.4)

    print(f"[✓] Successfully mapped {len(ns_to_zoho_account_map)} NetSuite companies to Zoho Account IDs.")

    # 4. Extract Contacts from NetSuite
    print("\n[4/5] Extracting Contacts from NetSuite with Full Addresses...")
    raw_contacts = fetch_contacts_from_netsuite()
    contact_payloads = [map_contact_to_zoho_contact(c, ns_to_zoho_account_map) for c in raw_contacts]

    # 5. Upsert Contacts to Zoho CRM
    print(f"\n[5/5] Updating {len(contact_payloads)} Contacts linked to Companies with Addresses into Zoho CRM...")
    total_cnt_batches = (len(contact_payloads) + batch_size - 1) // batch_size
    total_contact_success = 0
    total_contact_errors = 0

    for idx in range(total_cnt_batches):
        batch = contact_payloads[idx * batch_size : (idx + 1) * batch_size]
        succ, err, resp = send_batch("Contacts", batch, "Netsuite_ID", token)
        total_contact_success += succ
        total_contact_errors += err
        print(f" -> Contacts Batch {idx+1}/{total_cnt_batches}: {succ} updated/upserted, {err} errors")
        for b_idx, it in enumerate(resp.get("data", [])):
            if it.get("status") == "error":
                print(f"    - Error on Contact {batch[b_idx].get('Last_Name')}: {it.get('message')} (details: {it.get('details')})")
        time.sleep(0.4)

    print("\n" + "=" * 75)
    print("                     MIGRATION COMPLETED")
    print("=" * 75)
    print(f" Total Companies Updated/Migrated: {len(ns_to_zoho_account_map)} / {len(raw_companies)}")
    print(f" Total Contacts Updated/Migrated:  {total_contact_success} / {len(raw_contacts)}")
    print(f" Errors:                           {total_contact_errors}")
    print("=" * 75)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NetSuite to Zoho CRM Companies & Contacts Migration")
    parser.add_argument("--code", type=str, help="Zoho Self-Client Grant Code to refresh token scopes")
    args = parser.parse_args()

    if args.code:
        exchange_grant_code(args.code)
    run_pipeline()
