"""
NetSuite SuiteAnalytics Connect (OpenAccess ODBC) Connector with Token-Based Authentication (TBA).
Strictly enforces ReadOnlyGuard and instruments query performance via TelemetryTracker.
"""
import base64
import hashlib
import hmac
import secrets
import time
from typing import Dict, List, Tuple, Any, Optional, Union

import pyodbc

from config.settings import (
    NETSUITE_ACCOUNT_ID,
    NETSUITE_ROLE_ID,
    NETSUITE_HOST,
    NETSUITE_PORT,
    NETSUITE_DATA_SOURCE,
    NETSUITE_CONSUMER_KEY,
    NETSUITE_CONSUMER_SECRET,
    NETSUITE_TOKEN_ID,
    NETSUITE_TOKEN_SECRET,
)
from safeguards.read_only_guard import ReadOnlyGuard, ReadOnlyConnection
from benchmarking.telemetry import get_telemetry


class NetSuiteODBCConnector:
    """
    Connects to NetSuite SuiteAnalytics Connect via TBA Role 57.
    Guarantees 100% read-only operation, connection reuse across queries,
    and captures execution telemetry.
    """
    def __init__(self):
        self.account_id = NETSUITE_ACCOUNT_ID
        self.role_id = NETSUITE_ROLE_ID
        self.host = NETSUITE_HOST
        self.port = NETSUITE_PORT
        self.data_source = NETSUITE_DATA_SOURCE
        self.consumer_key = NETSUITE_CONSUMER_KEY
        self.consumer_secret = NETSUITE_CONSUMER_SECRET
        self.token_id = NETSUITE_TOKEN_ID
        self.token_secret = NETSUITE_TOKEN_SECRET
        self.telemetry = get_telemetry()
        self._connection: Optional[ReadOnlyConnection] = None

    def generate_token_password(self) -> str:
        """
        Generates the standard NetSuite TBA HMAC-SHA256 token password string:
        <AccountID>&<ConsumerKey>&<TokenID>&<Nonce>&<Timestamp>&<Signature>&HMAC-SHA256
        """
        nonce = secrets.token_hex(10)
        timestamp = str(int(time.time()))
        base_string = f"{self.account_id}&{self.consumer_key}&{self.token_id}&{nonce}&{timestamp}"
        key = f"{self.consumer_secret}&{self.token_secret}".encode("utf-8")
        sig_raw = hmac.new(key, base_string.encode("utf-8"), hashlib.sha256).digest()
        sig_b64 = base64.b64encode(sig_raw).decode("utf-8")
        return f"{base_string}&{sig_b64}&HMAC-SHA256"

    def get_connection(self, timeout: int = 30) -> ReadOnlyConnection:
        """
        Retrieves or establishes a persistent ODBC connection wrapped with ReadOnlyConnection.
        Reuses active connection across queries to prevent socket/DNS exhaustion.
        """
        if self._connection is not None:
            return self._connection

        token_pwd = self.generate_token_password()
        conn_str = (
            f"DSN=NetSuite;"
            f"CustomProperties=AccountID={self.account_id};RoleID={self.role_id};"
            f"UID=TBA;"
            f"PWD={{{token_pwd}}};"
        )
        raw_conn = pyodbc.connect(conn_str, timeout=timeout, autocommit=True)
        self._connection = ReadOnlyConnection(raw_conn)
        return self._connection

    def close(self):
        """Closes the underlying persistent ODBC connection."""
        if self._connection is not None:
            try:
                self._connection._conn.close()
            except Exception:
                pass
            self._connection = None

    def __enter__(self):
        self.get_connection()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    def execute_query(self, query: str, params: tuple = ()) -> Tuple[List[str], List[tuple]]:
        """
        Executes a validated read-only SQL query with connection reuse and reconnect fallback.
        """
        ReadOnlyGuard.validate_sql(query)
        start = time.perf_counter()
        rows = []
        col_names = []

        max_attempts = 2
        for attempt in range(max_attempts):
            try:
                conn = self.get_connection()
                cur = conn.cursor()
                try:
                    if params:
                        cur.execute(query, params)
                    else:
                        cur.execute(query)
                    if cur.description:
                        col_names = [d[0].lower() for d in cur.description]
                        rows = cur.fetchall()
                finally:
                    cur.close()
                break
            except Exception as e:
                # Do not retry ReadOnlyGuard violations
                if "ReadOnlyViolationError" in type(e).__name__:
                    raise
                # On transient connection drop or DNS glitch, close and retry once
                self.close()
                if attempt == max_attempts - 1:
                    raise

        elapsed = time.perf_counter() - start
        self.telemetry.record_odbc_query(query, elapsed, len(rows))
        return col_names, rows

    def fetch_customers(self, customer_ids: List[int]) -> List[Dict[str, Any]]:
        """
        Extracts comprehensive customer header fields from NetSuite `customer` table.
        """
        if not customer_ids:
            return []
        ids_str = ", ".join(str(int(cid)) for cid in customer_ids)
        query = f"""
            SELECT id, entityid, firstname, lastname, altname, email, phone, mobilephone,
                   homephone, altphone, custentity_nickname, custentity_professional_title,
                   custentity_website, custentity_ui_id_number, custentity_medallion_expiry_date,
                   giveaccess, custentity_bad_email_address, custentity_unsubscribed_email,
                   custentity_teacher_finance_req, custentity_teacher_pay_notes,
                   custentity_teacher_vase_stones_notes, custentity_old_bi_classes_taught,
                   custentity_old_ui_classes_taught, custentity_nm_cert_start, custentity_nm_cert_expire,
                   custentity_vm_practitioner_cert_start, custentity_vm_practitioner_cert_expire,
                   custentity_vm_technique_cert_tart, custentity_vm_technique_cert_expire,
                   custentity_year_first_taught, visits, firstvisit, lastvisit, referrer, comments, isperson,
                   custentity_gender, custentity_professional_category, custentity_birth_date,
                   custentity_birthday_acknowledgment, custentity_holiday_card, custentity_no_postal_promotions,
                   custentity_is_customer_therapist, custentity_spoken_languages, custentity_written_languages,
                   custentity_cs_technique_cert_start, custentity_cs_technique_expiration,
                   custentity_cs_diplomate_cert_start, custentity_cs_diplomate_cert_expiration,
                   creditholdoverride, custentity_iahp_listing_status, globalsubscriptionstatus,
                   clickstream, weblead
            FROM customer
            WHERE id IN ({ids_str})
        """
        col_names, rows = self.execute_query(query)
        result = []
        for row in rows:
            rec = {col_names[i]: row[i] for i in range(len(col_names))}
            result.append(rec)
        return result

    def fetch_customer(self, customer_id: int) -> Optional[Dict[str, Any]]:
        """Convenience single customer fetch."""
        records = self.fetch_customers([customer_id])
        return records[0] if records else None

    # -------------------------------------------------------------------------
    # ADDRESSES
    # -------------------------------------------------------------------------
    def fetch_addresses_batch(self, customer_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        """Extracts address book entries keyed by customer ID."""
        if not customer_ids:
            return {}
        ids_str = ", ".join(str(int(cid)) for cid in customer_ids)
        query = f"""
            SELECT ab.entity, ab.label, ab.defaultbilling, ab.defaultshipping,
                   a.addr1, a.addr2, a.city, a.state, a.zip, a.country
            FROM customeraddressbook ab
            JOIN customeraddressbookentityaddress a ON ab.addressbookaddress = a.nkey
            WHERE ab.entity IN ({ids_str})
        """
        col_names, rows = self.execute_query(query)
        addr_map: Dict[int, Dict[str, Any]] = {}
        for r in rows:
            rec = {col_names[i]: r[i] for i in range(len(col_names))}
            cid = rec["entity"]
            if cid not in addr_map:
                addr_map[cid] = {"billing": None, "shipping": None, "all_addresses": []}

            addr_clean = {
                "label": rec.get("label"),
                "addr1": rec.get("addr1"),
                "addr2": rec.get("addr2"),
                "city": rec.get("city"),
                "state": rec.get("state"),
                "zip": rec.get("zip"),
                "country": rec.get("country") or "United States"
            }
            addr_map[cid]["all_addresses"].append(addr_clean)

            if rec.get("defaultbilling") == "T":
                addr_map[cid]["billing"] = addr_clean
            if rec.get("defaultshipping") == "T":
                addr_map[cid]["shipping"] = addr_clean

        for cid, data in addr_map.items():
            if not data["billing"] and data["all_addresses"]:
                data["billing"] = data["all_addresses"][0]
            if not data["shipping"] and data["all_addresses"]:
                data["shipping"] = data["all_addresses"][0]

        return addr_map

    def fetch_addresses(self, customer: Union[int, List[int]]) -> Union[Dict[str, Any], Dict[int, Dict[str, Any]]]:
        """Polymorphic fetch: returns Dict[str, Any] for single customer, or Dict[int, Dict] for list."""
        if isinstance(customer, (list, tuple, set)):
            return self.fetch_addresses_batch(list(customer))
        batch = self.fetch_addresses_batch([customer])
        return batch.get(customer, {"billing": None, "shipping": None, "all_addresses": []})

    # -------------------------------------------------------------------------
    # LICENSES
    # -------------------------------------------------------------------------
    def fetch_licenses_batch(self, customer_ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
        """Extracts professional state licenses keyed by customer ID."""
        if not customer_ids:
            return {}
        ids_str = ", ".join(str(int(cid)) for cid in customer_ids)
        query = f"""
            SELECT l.custrecord_gs_customer, l.custrecord_gs_license_number,
                   s.shortname as state_code, l.custrecord_gs_expire_date,
                   l.custrecord_gs_professional_category
            FROM CUSTOMRECORD_GS_LICENSE_INFORMATION l
            LEFT JOIN state s ON l.custrecord_gs_state = s.id
            WHERE l.custrecord_gs_customer IN ({ids_str}) AND l.isinactive = 'F'
        """
        col_names, rows = self.execute_query(query)
        lic_map: Dict[int, List[Dict[str, Any]]] = {}
        for r in rows:
            rec = {col_names[i]: r[i] for i in range(len(col_names))}
            cid = rec["custrecord_gs_customer"]
            if cid not in lic_map:
                lic_map[cid] = []
            lic_map[cid].append({
                "license_number": rec.get("custrecord_gs_license_number"),
                "state": rec.get("state_code"),
                "expire_date": str(rec.get("custrecord_gs_expire_date"))[:10] if rec.get("custrecord_gs_expire_date") else None,
                "prof_category_id": rec.get("custrecord_gs_professional_category")
            })
        return lic_map

    def fetch_licenses(self, customer: Union[int, List[int]]) -> Union[List[Dict[str, Any]], Dict[int, List[Dict[str, Any]]]]:
        """Polymorphic fetch: returns List[dict] for single customer, or Dict[int, List] for list."""
        if isinstance(customer, (list, tuple, set)):
            return self.fetch_licenses_batch(list(customer))
        batch = self.fetch_licenses_batch([customer])
        return batch.get(customer, [])

    # -------------------------------------------------------------------------
    # CERTIFICATIONS
    # -------------------------------------------------------------------------
    def fetch_certifications_batch(self, customer_ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
        """Extracts certification records keyed by customer ID."""
        if not customer_ids:
            return {}
        ids_str = ", ".join(str(int(cid)) for cid in customer_ids)
        query = f"""
            SELECT c.custrecord_certified_customer, c.custrecord_certification,
                   l.name as cert_name, c.custrecord_certified_date
            FROM CUSTOMRECORD_CUSTOMER_CERTIFICATION c
            LEFT JOIN CUSTOMLIST_CERTIFICATION_LEVELS l ON c.custrecord_certification = l.id
            WHERE c.custrecord_certified_customer IN ({ids_str}) AND c.isinactive = 'F'
        """
        col_names, rows = self.execute_query(query)
        cert_map: Dict[int, List[Dict[str, Any]]] = {}
        for r in rows:
            rec = {col_names[i]: r[i] for i in range(len(col_names))}
            cid = rec["custrecord_certified_customer"]
            if cid not in cert_map:
                cert_map[cid] = []
            cert_map[cid].append({
                "cert_id": rec.get("custrecord_certification"),
                "cert_name": rec.get("cert_name"),
                "cert_date": str(rec.get("custrecord_certified_date"))[:10] if rec.get("custrecord_certified_date") else None
            })
        return cert_map

    def fetch_certifications(self, customer: Union[int, List[int]]) -> Union[List[Dict[str, Any]], Dict[int, List[Dict[str, Any]]]]:
        """Polymorphic fetch: returns List[dict] for single customer, or Dict[int, List] for list."""
        if isinstance(customer, (list, tuple, set)):
            return self.fetch_certifications_batch(list(customer))
        batch = self.fetch_certifications_batch([customer])
        return batch.get(customer, [])

    # -------------------------------------------------------------------------
    # WORKSHOPS & CLASSES
    # -------------------------------------------------------------------------
    def fetch_classes_batch(self, customer_ids: List[int], max_per_customer: int = 10) -> Dict[int, Dict[str, List[Dict[str, Any]]]]:
        """Extracts workshop transactions, segregating them into classes_taken (past) and future_classes (upcoming)."""
        if not customer_ids:
            return {}
        ids_str = ", ".join(str(int(cid)) for cid in customer_ids)
        query = f"""
            SELECT t.entity, t.id as tran_id, t.tranid, t.trandate, t.type as tran_type,
                   tl.item, i.fullname as item_name, i.custitem_start_date, i.custitem_end_date,
                   i.custitem_itemclasscode as class_code,
                   i.custitem_itemclasscity as city,
                   i.custitem_itemclassstate as state,
                   t.status as tran_status
            FROM transaction t
            JOIN transactionline tl ON t.id = tl.transaction
            JOIN item i ON tl.item = i.id
            WHERE t.entity IN ({ids_str})
              AND t.type IN ('CustInvc', 'CashSale')
              AND i.custitem_itemclasscode IS NOT NULL
              AND i.custitem_start_date IS NOT NULL
            ORDER BY t.trandate DESC
        """
        col_names, rows = self.execute_query(query)
        classes_map: Dict[int, Dict[str, List[Dict[str, Any]]]] = {}
        now_str = time.strftime("%Y-%m-%d")

        for r in rows:
            rec = {col_names[i]: r[i] for i in range(len(col_names))}
            cid = rec["entity"]
            if cid not in classes_map:
                classes_map[cid] = {"classes_taken": [], "future_classes": []}

            # Filter out voided transactions
            if rec.get("tran_status") == "V":
                continue

            start_d = str(rec.get("custitem_start_date"))[:10] if rec.get("custitem_start_date") else None
            end_d = str(rec.get("custitem_end_date"))[:10] if rec.get("custitem_end_date") else start_d
            tran_d = str(rec.get("trandate"))[:10] if rec.get("trandate") else None

            item_data = {
                "tran_id": rec.get("tran_id"),
                "tranid": rec.get("tranid"),
                "tran_date": tran_d,
                "class_code": (rec.get("class_code") or "").strip(),
                "item_name": rec.get("item_name"),
                "start_date": start_d,
                "end_date": end_d,
                "city": rec.get("city"),
                "state": rec.get("state")
            }

            if start_d and start_d >= now_str:
                if len(classes_map[cid]["future_classes"]) < max_per_customer:
                    classes_map[cid]["future_classes"].append(item_data)
            else:
                if len(classes_map[cid]["classes_taken"]) < max_per_customer:
                    classes_map[cid]["classes_taken"].append(item_data)

        return classes_map

    def fetch_classes(self, customer: Union[int, List[int]], max_per_customer: int = 10) -> Union[Tuple[List[Dict[str, Any]], List[Dict[str, Any]]], Dict[int, Dict[str, List[Dict[str, Any]]]]]:
        """Polymorphic fetch: returns (classes_taken, future_classes) for single customer, or Dict[int, Dict] for list."""
        if isinstance(customer, (list, tuple, set)):
            return self.fetch_classes_batch(list(customer), max_per_customer=max_per_customer)
        batch = self.fetch_classes_batch([customer], max_per_customer=max_per_customer)
        data = batch.get(customer, {"classes_taken": [], "future_classes": []})
        return (data.get("classes_taken", []), data.get("future_classes", []))

    # -------------------------------------------------------------------------
    # INVOICES
    # -------------------------------------------------------------------------
    def fetch_invoices_batch(self, customer_ids: List[int], max_per_customer: int = 5) -> Dict[int, List[Dict[str, Any]]]:
        """Extracts invoice transactions for customers."""
        if not customer_ids:
            return {}
        ids_str = ", ".join(str(int(cid)) for cid in customer_ids)
        query = f"""
            SELECT id, entity, tranid, trandate, type, foreigntotal, status, memo
            FROM transaction
            WHERE entity IN ({ids_str})
            ORDER BY trandate DESC
        """
        col_names, rows = self.execute_query(query)
        tx_map: Dict[int, List[Dict[str, Any]]] = {}
        for r in rows:
            rec = {col_names[i]: r[i] for i in range(len(col_names))}
            cid = rec["entity"]
            if cid not in tx_map:
                tx_map[cid] = []
            if len(tx_map[cid]) < max_per_customer:
                tx_map[cid].append({
                    "id": rec.get("id"),
                    "tranid": rec.get("tranid"),
                    "trandate": str(rec.get("trandate"))[:10] if rec.get("trandate") else None,
                    "type": rec.get("type"),
                    "foreigntotal": float(rec.get("foreigntotal")) if rec.get("foreigntotal") is not None else 0.0,
                    "status": rec.get("status"),
                    "memo": rec.get("memo")
                })
        return tx_map

    def fetch_invoices(self, customer: Union[int, List[int]], max_per_customer: int = 5) -> Union[List[Dict[str, Any]], Dict[int, List[Dict[str, Any]]]]:
        """Polymorphic fetch: returns List[dict] for single customer, or Dict[int, List] for list."""
        if isinstance(customer, (list, tuple, set)):
            return self.fetch_invoices_batch(list(customer), max_per_customer=max_per_customer)
        batch = self.fetch_invoices_batch([customer], max_per_customer=max_per_customer)
        return batch.get(customer, [])

    # -------------------------------------------------------------------------
    # PEI (PROVISIONAL EDUCATION INFO)
    # -------------------------------------------------------------------------
    def fetch_pei_batch(self, customer_ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
        """Extracts provisional education info (PEI) records from `CUSTOMRECORD_PEI`."""
        if not customer_ids:
            return {}
        ids_str = ", ".join(str(int(cid)) for cid in customer_ids)
        query = f"""
            SELECT id, name, custrecord_customer, custrecord_message, custrecord_blocking_message
            FROM CUSTOMRECORD_PEI
            WHERE custrecord_customer IN ({ids_str}) AND isinactive = 'F'
        """
        col_names, rows = self.execute_query(query)
        pei_map: Dict[int, List[Dict[str, Any]]] = {}
        for r in rows:
            rec = {col_names[i]: r[i] for i in range(len(col_names))}
            cid = rec["custrecord_customer"]
            if cid not in pei_map:
                pei_map[cid] = []
            pei_map[cid].append({
                "id": rec.get("id"),
                "name": rec.get("name"),
                "message": rec.get("custrecord_message"),
                "is_blocking": (rec.get("custrecord_blocking_message") == "T")
            })
        return pei_map

    def fetch_pei(self, customer: Union[int, List[int]]) -> Union[List[Dict[str, Any]], Dict[int, List[Dict[str, Any]]]]:
        """Polymorphic fetch: returns List[dict] for single customer, or Dict[int, List] for list."""
        if isinstance(customer, (list, tuple, set)):
            return self.fetch_pei_batch(list(customer))
        batch = self.fetch_pei_batch([customer])
        return batch.get(customer, [])

    # -------------------------------------------------------------------------
    # MESSAGES / HISTORICAL EMAILS
    # -------------------------------------------------------------------------
    def fetch_messages_batch(self, customer_ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
        """Extracts customer communication messages from `message` table."""
        if not customer_ids:
            return {}
        ids_str = ", ".join(str(int(cid)) for cid in customer_ids)
        query = f"""
            SELECT id, entity, recipient, authoremail, recipientemail, subject,
                   datetime, messagedate, message, incoming
            FROM message
            WHERE entity IN ({ids_str}) OR recipient IN ({ids_str})
        """
        msg_map: Dict[int, List[Dict[str, Any]]] = {cid: [] for cid in customer_ids}
        try:
            col_names, rows = self.execute_query(query)
            for r in rows:
                rec = {col_names[i]: r[i] for i in range(len(col_names))}
                cid = rec.get("entity") or rec.get("recipient")
                if cid and cid in msg_map:
                    msg_map[cid].append(rec)
        except Exception as e:
            # Fallback if NetSuite ODBC role has restricted permissions on Message table
            print(f"   [NOTE] NetSuite Message table query returned: {e}. Defaulting to empty message list.", flush=True)

        return msg_map

    def fetch_messages(self, customer: Union[int, List[int]]) -> Union[List[Dict[str, Any]], Dict[int, List[Dict[str, Any]]]]:
        """Polymorphic fetch: returns List[dict] for single customer, or Dict[int, List] for list."""
        if isinstance(customer, (list, tuple, set)):
            return self.fetch_messages_batch(list(customer))
        batch = self.fetch_messages_batch([customer])
        return batch.get(customer, [])

    def fetch_modified_records(self, table: str, watermark: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        CDC delta query using OpenAccess ODBC timestamp escape syntax:
        WHERE lastmodifieddate > {ts '<watermark>'}
        """
        # Whitelist safe table names
        allowed_tables = {"customer", "transaction", "message", "customrecord_pei", "customrecord_gs_license_information"}
        if table.lower() not in allowed_tables:
            raise ValueError(f"Table '{table}' not supported for CDC queries.")

        cols = "id, entityid, email, datecreated, lastmodifieddate" if table.lower() == "customer" else "id, lastmodifieddate"
        query = f"""
            SELECT TOP {int(limit)} {cols}
            FROM {table}
            WHERE lastmodifieddate > {{ts '{watermark}'}}
            ORDER BY lastmodifieddate ASC, id ASC
        """
        col_names, rows = self.execute_query(query)
        delta_records = []
        for r in rows:
            rec = {col_names[i]: r[i] for i in range(len(col_names))}
            delta_records.append(rec)
        return delta_records
