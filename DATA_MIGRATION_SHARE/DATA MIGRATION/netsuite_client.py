"""
NetSuite SuiteAnalytics Connect (ODBC TBA) Client.
Provides secure database connection and extraction for Customers, Addresses, Transactions, and PEI records.
"""
import time
import secrets
import hmac
import hashlib
import base64
import pyodbc
try:
    from .config import (
        NETSUITE_ACCOUNT_ID,
        NETSUITE_ROLE_ID,
        NETSUITE_CONSUMER_KEY,
        NETSUITE_CONSUMER_SECRET,
        NETSUITE_TOKEN_ID,
        NETSUITE_TOKEN_SECRET
    )
except ImportError:
    from config import (
        NETSUITE_ACCOUNT_ID,
        NETSUITE_ROLE_ID,
        NETSUITE_CONSUMER_KEY,
        NETSUITE_CONSUMER_SECRET,
        NETSUITE_TOKEN_ID,
        NETSUITE_TOKEN_SECRET
    )

class NetSuiteClient:
    def __init__(self):
        self.account_id = NETSUITE_ACCOUNT_ID
        self.role_id = NETSUITE_ROLE_ID
        self.consumer_key = NETSUITE_CONSUMER_KEY
        self.consumer_secret = NETSUITE_CONSUMER_SECRET
        self.token_id = NETSUITE_TOKEN_ID
        self.token_secret = NETSUITE_TOKEN_SECRET

    def generate_token_password(self):
        nonce = secrets.token_hex(10)
        timestamp = str(int(time.time()))
        base_string = f"{self.account_id}&{self.consumer_key}&{self.token_id}&{nonce}&{timestamp}"
        key = f"{self.consumer_secret}&{self.token_secret}".encode("utf-8")
        sig_raw = hmac.new(key, base_string.encode("utf-8"), hashlib.sha256).digest()
        sig_b64 = base64.b64encode(sig_raw).decode("utf-8")
        return f"{base_string}&{sig_b64}&HMAC-SHA256"

    def get_connection(self, timeout=30):
        token_pwd = self.generate_token_password()
        conn_str = (
            f"DSN=NetSuite;"
            f"CustomProperties=AccountID={self.account_id};RoleID={self.role_id};"
            f"UID=TBA;"
            f"PWD={{{token_pwd}}};"
        )
        return pyodbc.connect(conn_str, timeout=timeout, autocommit=True)

    def fetch_customers(self, customer_ids):
        """
        Fetches full customer records for the specified customer IDs,
        including all demographic, marketing, instructor, and certification columns.
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        ids_str = ",".join(str(i) for i in customer_ids)
        
        sql = f"""
        SELECT 
            id, entityid, firstname, lastname, altname, email, phone, mobilephone,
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
        cursor.execute(sql)
        cols = [d[0].lower() for d in cursor.description]
        rows = cursor.fetchall()
        
        records = []
        for r in rows:
            rec = {cols[i]: r[i] for i in range(len(cols))}
            records.append(rec)
            
        cursor.close()
        conn.close()
        return records

    def fetch_addresses(self, customer_ids):
        """
        Fetches all addresses (primary billing, primary shipping, and all addressbook entries)
        for the specified customer IDs.
        Returns a dict: { 
            customer_id: { 
                'billing': addr_dict, 
                'shipping': addr_dict,
                'all_addresses': [ addr_dict, ... ]
            } 
        }
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        ids_str = ",".join(str(i) for i in customer_ids)
        
        sql = f"""
        SELECT 
            ab.entity, ab.label, ab.defaultbilling, ab.defaultshipping, 
            a.addr1, a.addr2, a.city, a.state, a.zip, a.country
        FROM customeraddressbook ab
        JOIN customeraddressbookentityaddress a ON ab.addressbookaddress = a.nkey
        WHERE ab.entity IN ({ids_str})
        """
        cursor.execute(sql)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        addr_map = {}
        for r in rows:
            cid = r[0]
            if cid not in addr_map:
                addr_map[cid] = {"billing": None, "shipping": None, "all_addresses": []}
            
            c_val = r[9] or "US"
            c_name = "United States" if c_val == "US" else ("Canada" if c_val == "CA" else c_val)
            addr_data = {
                "label": r[1] or "",
                "defaultbilling": (r[2] == 'T'),
                "defaultshipping": (r[3] == 'T'),
                "addr1": r[4] or "",
                "addr2": r[5] or "",
                "city": r[6] or "",
                "state": r[7] or "",
                "zip": r[8] or "",
                "country": c_name
            }
            addr_map[cid]["all_addresses"].append(addr_data)
            if r[2] == 'T' and not addr_map[cid]["billing"]:
                addr_map[cid]["billing"] = addr_data
            if r[3] == 'T' and not addr_map[cid]["shipping"]:
                addr_map[cid]["shipping"] = addr_data
                
        # Ensure billing and shipping have fallbacks if default flag wasn't set
        for cid, data in addr_map.items():
            if not data["billing"] and data["all_addresses"]:
                data["billing"] = data["all_addresses"][0]
            if not data["shipping"] and data["billing"]:
                data["shipping"] = data["billing"]

        return addr_map

    def fetch_licenses(self, customer_ids):
        """
        Fetches professional license records from CUSTOMRECORD_GS_LICENSE_INFORMATION
        joined with the state table to resolve short state codes (FL, CO, WA, etc.).
        Returns a dict: { customer_id: [ lic_dict, ... ] }
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        ids_str = ",".join(str(i) for i in customer_ids)

        sql = f"""
        SELECT l.custrecord_gs_customer, l.custrecord_gs_license_number, 
               s.shortname as state_code, l.custrecord_gs_expire_date, 
               l.custrecord_gs_professional_category
        FROM CUSTOMRECORD_GS_LICENSE_INFORMATION l
        LEFT JOIN state s ON l.custrecord_gs_state = s.id
        WHERE l.custrecord_gs_customer IN ({ids_str}) AND l.isinactive = 'F'
        """
        cursor.execute(sql)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()

        lic_map = {}
        for r in rows:
            cid = r[0]
            if cid not in lic_map:
                lic_map[cid] = []
            lic_map[cid].append({
                "license_number": r[1] or "",
                "state": r[2] or "",
                "expire_date": str(r[3])[:10] if r[3] else None,
                "prof_category_id": r[4]
            })
        return lic_map

    def fetch_certifications(self, customer_ids):
        """
        Fetches certifications from CUSTOMRECORD_CUSTOMER_CERTIFICATION
        joined with CUSTOMLIST_CERTIFICATION_LEVELS.
        Returns a dict: { customer_id: [ cert_dict, ... ] }
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        ids_str = ",".join(str(i) for i in customer_ids)

        sql = f"""
        SELECT c.custrecord_certified_customer, c.custrecord_certification,
               l.name as cert_name, c.custrecord_certified_date
        FROM CUSTOMRECORD_CUSTOMER_CERTIFICATION c
        LEFT JOIN CUSTOMLIST_CERTIFICATION_LEVELS l ON c.custrecord_certification = l.id
        WHERE c.custrecord_certified_customer IN ({ids_str}) AND c.isinactive = 'F'
        """
        cursor.execute(sql)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()

        cert_map = {}
        for r in rows:
            cid = r[0]
            if cid not in cert_map:
                cert_map[cid] = []
            cert_map[cid].append({
                "cert_id": r[1],
                "cert_name": r[2] or "",
                "cert_date": str(r[3])[:10] if r[3] else None
            })
        return cert_map

    def fetch_real_classes(self, customer_ids, max_per_customer=10):
        """
        Fetches authentic class registrations / attendance from transactions, transaction lines, and items.
        Separates into:
        - 'classes_taken': completed classes where end date < current date
        - 'future_classes': upcoming registered classes where start date >= current date
        Excludes voided transactions (status == 'V') and non-class items.
        Returns a dict: { customer_id: { 'classes_taken': [...], 'future_classes': [...] } }
        """
        import datetime
        now = datetime.datetime.now()

        conn = self.get_connection()
        cursor = conn.cursor()
        classes_map = {}

        for cid in customer_ids:
            sql = f"""
            SELECT 
                t.id as tran_id, t.tranid, t.trandate, t.type as tran_type,
                tl.item, i.fullname as item_name, i.custitem_start_date, i.custitem_end_date,
                i.custitem_itemclasscode as class_code,
                i.custitem_itemclasscity as city,
                i.custitem_itemclassstate as state,
                t.status as tran_status
            FROM transaction t
            JOIN transactionline tl ON t.id = tl.transaction
            JOIN item i ON tl.item = i.id
            WHERE t.entity = {cid} 
              AND t.type IN ('CustInvc', 'CashSale')
              AND i.custitem_itemclasscode IS NOT NULL
              AND i.custitem_start_date IS NOT NULL
            ORDER BY t.trandate DESC
            """
            cursor.execute(sql)
            rows = cursor.fetchall()
            
            taken_list = []
            future_list = []
            seen_taken = set()
            seen_future = set()

            for r in rows:
                tran_status = (r[11] or "").strip()
                # Exclude voided ('V') or cancelled/invalid transaction lines
                if tran_status == 'V' or tran_status not in ('A', 'B', 'C'):
                    continue

                code_str = (r[8] or "").strip()
                if not code_str:
                    continue

                end_dt = r[7] or r[6]
                start_dt = r[6]
                item_dict = {
                    "tran_id": r[0],
                    "tran_code": r[1] or str(r[0]),
                    "tran_date": str(r[2])[:10] if r[2] else None,
                    "tran_type": r[3],
                    "item_id": r[4],
                    "item_name": r[5] or "",
                    "start_date": str(r[6])[:10] if r[6] else None,
                    "end_date": str(r[7])[:10] if r[7] else (str(r[6])[:10] if r[6] else None),
                    "class_code": code_str,
                    "city": r[9] or "",
                    "state": r[10] or "",
                    "status": tran_status
                }

                if end_dt and end_dt < now:
                    if code_str not in seen_taken and len(taken_list) < max_per_customer:
                        seen_taken.add(code_str)
                        taken_list.append(item_dict)
                elif start_dt and start_dt >= now:
                    if code_str not in seen_future and len(future_list) < max_per_customer:
                        seen_future.add(code_str)
                        future_list.append(item_dict)

            classes_map[cid] = {
                "classes_taken": taken_list,
                "future_classes": future_list
            }

        cursor.close()
        conn.close()
        return classes_map



    def fetch_transactions(self, customer_ids, max_per_customer=3):
        """
        Fetches up to max_per_customer transactions per customer.
        Returns a dict: { customer_id: [ tx_dict, ... ] }
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        tx_map = {}
        
        for cid in customer_ids:
            cursor.execute(f"""
                SELECT id, tranid, trandate, type, foreigntotal, status, memo 
                FROM transaction 
                WHERE entity = {cid} AND ROWNUM <= {max_per_customer}
                ORDER BY trandate DESC
            """)
            rows = cursor.fetchall()
            tx_map[cid] = [
                {
                    "id": r[0],
                    "tranid": r[1] or str(r[0]),
                    "trandate": str(r[2])[:10] if r[2] else None,
                    "type": r[3],
                    "foreigntotal": float(r[4]) if r[4] is not None else 0.0,
                    "status": r[5],
                    "memo": r[6] or ""
                }
                for r in rows
            ]
            
        cursor.close()
        conn.close()
        return tx_map

    def fetch_pei_records(self, customer_ids):
        """
        Fetches PEI (Provisional Education Info) notes for the specified customer IDs.
        Returns a dict: { customer_id: [ pei_dict, ... ] }
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        ids_str = ",".join(str(i) for i in customer_ids)
        
        sql = f"""
        SELECT id, name, custrecord_customer, custrecord_message, custrecord_blocking_message 
        FROM CUSTOMRECORD_PEI 
        WHERE custrecord_customer IN ({ids_str}) AND isinactive = 'F'
        """
        cursor.execute(sql)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        pei_map = {}
        for r in rows:
            cid = r[2]
            if cid not in pei_map:
                pei_map[cid] = []
            pei_map[cid].append({
                "id": r[0],
                "name": r[1] or "PEI Note",
                "customer_id": r[2],
                "message": r[3] or "",
                "is_blocking": True if r[4] == 'T' else False
            })
        return pei_map
