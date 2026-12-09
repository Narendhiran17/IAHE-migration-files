"""
NetSuite SuiteAnalytics Connect (ODBC) read-only data extractor.
Rule 1 strictly enforced: NO SQL JOINs for related lists.
Parent and child records are fetched with separate queries.
"""
import base64
import hashlib
import hmac
import os
import secrets
import time
from typing import Any, Dict, List, Optional, Tuple

import pyodbc

from config import NS_ODBC_CONN


class ReadOnlyViolationError(RuntimeError):
    """Raised if any non-SELECT query is attempted against NetSuite."""


def _validate_select_only(sql: str) -> None:
    stripped = sql.strip().upper()
    if not stripped.startswith("SELECT"):
        raise ReadOnlyViolationError(f"Blocked non-SELECT SQL: {sql[:120]}")
    for forbidden in ("INSERT ", "UPDATE ", "DELETE ", "DROP ", "ALTER ", "TRUNCATE ", "MERGE "):
        if forbidden in stripped:
            raise ReadOnlyViolationError(f"Blocked write keyword '{forbidden.strip()}' in SQL.")


def _build_tba_conn_str() -> str:
    """Builds NetSuite ODBC TBA connection string if NS_ODBC_CONN env var is not explicitly provided."""
    account_id = os.environ.get("NETSUITE_ACCOUNT_ID", "698760")
    role_id = os.environ.get("NETSUITE_ROLE_ID", "57")
    ck = os.environ.get("NETSUITE_CONSUMER_KEY", "")
    cs = os.environ.get("NETSUITE_CONSUMER_SECRET", "")
    tid = os.environ.get("NETSUITE_TOKEN_ID", "")
    tsec = os.environ.get("NETSUITE_TOKEN_SECRET", "")
    nonce = secrets.token_hex(10)
    ts = str(int(time.time()))
    base = f"{account_id}&{ck}&{tid}&{nonce}&{ts}"
    key = f"{cs}&{tsec}".encode("utf-8")
    sig = base64.b64encode(hmac.new(key, base.encode("utf-8"), hashlib.sha256).digest()).decode("utf-8")
    pwd = f"{base}&{sig}&HMAC-SHA256"
    return f"DSN=NetSuite;CustomProperties=AccountID={account_id};RoleID={role_id};UID=TBA;PWD={{{pwd}}};"


class NetSuiteExtractor:
    """Read-only NetSuite ODBC extractor using separate no-JOIN queries per entity."""

    def __init__(self, conn_str: str = NS_ODBC_CONN):
        self.conn_str = conn_str
        self._conn = None

    def _get_conn(self):
        if self._conn is not None:
            return self._conn
        cs = self.conn_str or _build_tba_conn_str()
        self._conn = pyodbc.connect(cs, timeout=30, autocommit=True)
        return self._conn

    def close(self):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def query(self, sql: str, params: Tuple[Any, ...] = ()) -> List[Dict[str, Any]]:
        _validate_select_only(sql)
        for attempt in range(2):
            try:
                conn = self._get_conn()
                cur = conn.cursor()
                try:
                    cur.execute(sql, params) if params else cur.execute(sql)
                    if not cur.description:
                        return []
                    cols = [d[0].lower() for d in cur.description]
                    return [dict(zip(cols, r)) for r in cur.fetchall()]
                finally:
                    cur.close()
            except Exception:
                self.close()
                if attempt == 1:
                    raise
        return []

    # ------------------------------------------------------------------
    # Parent Customer
    # ------------------------------------------------------------------
    def fetch_customer(self, customer_id: int) -> Optional[Dict[str, Any]]:
        rows = self.query("SELECT * FROM customer WHERE id = ?", (int(customer_id),))
        return rows[0] if rows else None

    # ------------------------------------------------------------------
    # Addresses (Separate queries, no JOIN)
    # ------------------------------------------------------------------
    def fetch_addresses(self, customer_id: int) -> List[Dict[str, Any]]:
        books = self.query("SELECT * FROM customeraddressbook WHERE entity = ?", (int(customer_id),))
        if not books:
            return []
        nkeys = [str(int(b["addressbookaddress"])) for b in books if b.get("addressbookaddress")]
        addr_by_nkey: Dict[Any, Dict[str, Any]] = {}
        if nkeys:
            rows = self.query(
                f"SELECT * FROM customeraddressbookentityaddress WHERE nkey IN ({', '.join(nkeys)})"
            )
            for r in rows:
                addr_by_nkey[r["nkey"]] = r
        merged = []
        for b in books:
            detail = addr_by_nkey.get(b.get("addressbookaddress"), {})
            merged.append({**b, **detail})
        return merged

    # ------------------------------------------------------------------
    # Contacts (Separate query)
    # ------------------------------------------------------------------
    def fetch_contacts(self, customer_id: int) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM contact WHERE company = ?", (int(customer_id),))

    # ------------------------------------------------------------------
    # Licenses (Separate queries, no JOIN)
    # ------------------------------------------------------------------
    def fetch_licenses(self, customer_id: int) -> List[Dict[str, Any]]:
        lics = self.query(
            "SELECT * FROM CUSTOMRECORD_GS_LICENSE_INFORMATION WHERE custrecord_gs_customer = ?",
            (int(customer_id),),
        )
        if not lics:
            return []
        state_ids = sorted({str(int(l["custrecord_gs_state"])) for l in lics if l.get("custrecord_gs_state")})
        cat_ids = sorted({str(int(l["custrecord_gs_professional_category"])) for l in lics if l.get("custrecord_gs_professional_category")})

        state_map = {}
        if state_ids:
            for r in self.query(f"SELECT id, shortname, fullname FROM state WHERE id IN ({', '.join(state_ids)})"):
                state_map[r["id"]] = r

        cat_map = {}
        if cat_ids:
            for r in self.query(f"SELECT id, name FROM CUSTOMLIST_IHAE_PROFESSIONS WHERE id IN ({', '.join(cat_ids)})"):
                cat_map[r["id"]] = r["name"]

        for l in lics:
            st = state_map.get(l.get("custrecord_gs_state"), {})
            l["_state_code"] = st.get("shortname")
            l["_prof_category_name"] = cat_map.get(l.get("custrecord_gs_professional_category"))
        return lics

    # ------------------------------------------------------------------
    # User Notes (Separate queries for notes, employees, note types)
    # ------------------------------------------------------------------
    def fetch_notes(self, customer_id: int) -> List[Dict[str, Any]]:
        notes = self.query("SELECT * FROM CustomerNote WHERE entity = ? ORDER BY notedate ASC, id ASC", (int(customer_id),))
        if not notes:
            return []
        author_ids = sorted({str(int(n["author"])) for n in notes if n.get("author")})
        type_ids = sorted({str(int(n["notetype"])) for n in notes if n.get("notetype")})

        emp_map = {}
        if author_ids:
            for r in self.query(f"SELECT id, entityid, firstname, lastname FROM employee WHERE id IN ({', '.join(author_ids)})"):
                emp_map[r["id"]] = r.get("entityid") or f"{r.get('firstname', '')} {r.get('lastname', '')}".strip()

        type_map = {}
        if type_ids:
            for r in self.query(f"SELECT id, name FROM NoteType WHERE id IN ({', '.join(type_ids)})"):
                type_map[r["id"]] = r["name"]

        for n in notes:
            n["_author_name"] = emp_map.get(n.get("author"), str(n.get("author") or "System"))
            n["_note_type_name"] = type_map.get(n.get("notetype"), "")
        return notes

    # ------------------------------------------------------------------
    # Transactions, Lines, and Items (3 separate queries, NO JOINs)
    # ------------------------------------------------------------------
    def fetch_transactions_and_items(self, customer_id: int) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[int, Dict[str, Any]]]:
        txs = self.query(
            "SELECT * FROM transaction WHERE entity = ? ORDER BY trandate DESC, id DESC",
            (int(customer_id),),
        )
        if not txs:
            return [], [], {}

        tx_ids = [str(int(t["id"])) for t in txs]
        lines: List[Dict[str, Any]] = []
        for i in range(0, len(tx_ids), 100):
            chunk = ", ".join(tx_ids[i : i + 100])
            lines.extend(
                self.query(
                    f"SELECT * FROM transactionline WHERE transaction IN ({chunk}) ORDER BY transaction DESC, linesequencenumber ASC"
                )
            )

        item_ids = sorted({str(int(l["item"])) for l in lines if l.get("item") and int(l["item"]) > 0})
        items_by_id: Dict[int, Dict[str, Any]] = {}
        for i in range(0, len(item_ids), 100):
            chunk = ", ".join(item_ids[i : i + 100])
            for it in self.query(f"SELECT * FROM item WHERE id IN ({chunk})"):
                items_by_id[int(it["id"])] = it

        return txs, lines, items_by_id

    # ------------------------------------------------------------------
    # Messages / Emails (Separate query)
    # ------------------------------------------------------------------
    def fetch_messages(self, customer_id: int) -> List[Dict[str, Any]]:
        return self.query(
            "SELECT id, entity, recipient, authoremail, recipientemail, subject, datetime, messagedate, incoming, message FROM message WHERE entity = ? OR recipient = ? ORDER BY datetime DESC, id DESC",
            (int(customer_id), int(customer_id)),
        )

    # ------------------------------------------------------------------
    # Subscriptions & Multi-select MAP tables (Separate queries)
    # ------------------------------------------------------------------
    def fetch_subscriptions(self, customer_id: int) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM CustomerSubscriptions WHERE entity = ?", (int(customer_id),))

    def fetch_map_ids(self, table_name: str, customer_id: int) -> List[int]:
        allowed = {
            "MAP_customer_custentity_course_available",
            "MAP_customer_custentity_course_prospect",
            "MAP_customer_custentity_teaching_assistant",
        }
        if table_name not in allowed:
            raise ValueError(f"Unsupported map table: {table_name}")
        rows = self.query(f"SELECT maptwo FROM {table_name} WHERE mapone = ?", (int(customer_id),))
        return [int(r["maptwo"]) for r in rows if r.get("maptwo") is not None]
