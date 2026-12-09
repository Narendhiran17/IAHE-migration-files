"""
Customer 360 Deep Extractor (NetSuite2.com ODBC).
Retrieves all Customer UI sections and child tables for a single NetSuite Customer.
"""
from datetime import datetime, timezone
from typing import Any

from app.connectors.netsuite.odbc_client import NetSuiteODBCClient

FULL_CUSTOMER_COLUMNS = (
    "id, entityid, companyname, firstname, lastname, altname, email, phone, "
    "mobilephone, homephone, altphone, fax, url, isperson, isinactive, entitystatus, currency, "
    "balancesearch, overduebalancesearch, depositbalancesearch, unbilledorderssearch, "
    "daysoverduesearch, creditlimit, creditholdoverride, oncredithold, terms, pricelevel, "
    "taxable, taxexempt, datecreated, lastmodifieddate, "
    "custentity_nickname, custentity_professional_title, custentity_website, "
    "custentity_ui_id_number, custentity_medallion_expiry_date, giveaccess, "
    "custentity_bad_email_address, custentity_unsubscribed_email, custentity_bad_address, "
    "custentity_teacher_finance_req, custentity_teacher_pay_notes, "
    "custentity_old_bi_classes_taught, custentity_old_ui_classes_taught, "
    "custentity_levels_taught, custentity_can_teach_30, custentity_year_first_taught, "
    "custentity_nm_cert_start, custentity_nm_cert_expire, "
    "custentity_vm_practitioner_cert_start, custentity_vm_practitioner_cert_expire, "
    "custentity_vm_technique_cert_tart, custentity_vm_technique_cert_expire, "
    "custentity_cs_technique_cert_start, custentity_cs_technique_expiration, "
    "custentity_cs_diplomate_cert_start, custentity_cs_diplomate_cert_expiration, "
    "custentity_ldt_technique_cert_start, custentity_ldt_technique_cert_expire, "
    "custentity_pa_cert_start, custentity_pa_cert_expire, "
    "custentity_zb_certificate_start, custentity_zb_certificate_expire, "
    "visits, firstvisit, lastvisit, lastpagevisited, referrer, weblead, comments, "
    "custentity_gender, custentity_birth_date, custentity_preferred_pronoun, "
    "custentity_holiday_card, custentity_no_postal_promotions, "
    "custentity_bi_opt_out_upledger_only, custentity_ui_opt_out_barral_only, "
    "custentity_hear_about_us, custentity_name_source, leadsource, "
    "custentity_is_customer_therapist, custentity_therapist_name, "
    "custentity_spoken_languages, custentity_written_languages, "
    "custentity_seminar_location_preference, custentity_texting_preference, emailpreference, "
    "custentity_satellite, custentity_satellite_affiliation, custentity_affiliate_mgd_countries, "
    "custentity_association_member, custentity_iahp_listing_status, custentity_iahe_iahp_auto_renew, "
    "custentity_iahp_membership_start_date, custentity_iahp_membership_end_date, "
    "custentity_contract_start_date_affiliate, custentity_contract_end_date_affiliate, "
    "custentity_contr_start_date_bi_sat, custentity_contr_end_bi_sat, "
    "custentity_license_notes, globalsubscriptionstatus"
)

MAP_TABLES = (
    ("teacher", "MAP_customer_custentity_teacher"),
    ("teaching_assistant", "MAP_customer_custentity_teaching_assistant"),
    ("presenter", "MAP_customer_custentity_presenter"),
    ("mentor", "MAP_customer_custentity_mentor"),
    ("study_group_leader", "MAP_customer_custentity_study_group_leader"),
    ("course_available", "MAP_customer_custentity_course_available"),
    ("course_prospect", "MAP_customer_custentity_course_prospect"),
    ("spoken_languages", "MAP_customer_custentity_spoken_languages"),
    ("written_languages", "MAP_customer_custentity_written_languages"),
)


class Customer360Extractor:
    def __init__(self, odbc: NetSuiteODBCClient):
        self.odbc = odbc

    def _safe_query(self, sql: str) -> list[dict[str, Any]]:
        try:
            return self.odbc.execute_query(sql)
        except Exception:
            return []

    def fetch_customer_360(self, customer_id: int) -> dict[str, Any] | None:
        cid = int(customer_id)
        cust_rows = self.odbc.execute_query(f"SELECT {FULL_CUSTOMER_COLUMNS} FROM customer WHERE id = {cid}")
        if not cust_rows:
            return None

        record = dict(cust_rows[0])

        addr_rows = self._safe_query(
            f"""
            SELECT ab.addressbookaddress AS addressbookid, ab.label, ab.defaultbilling, ab.defaultshipping,
                   a.addr1, a.addr2, a.city, a.state, a.zip, a.country
            FROM customeraddressbook ab
            JOIN customeraddressbookentityaddress a ON ab.addressbookaddress = a.nkey
            WHERE ab.entity = {cid}
            """
        )

        licenses = self._safe_query(
            f"""
            SELECT l.id, l.custrecord_gs_license_number AS license_number,
                   s.shortname AS state_code, l.custrecord_gs_expire_date AS expire_date,
                   l.custrecord_gs_professional_category AS prof_category_id
            FROM CUSTOMRECORD_GS_LICENSE_INFORMATION l
            LEFT JOIN state s ON l.custrecord_gs_state = s.id
            WHERE l.custrecord_gs_customer = {cid} AND l.isinactive = 'F'
            """
        )

        certifications = self._safe_query(
            f"""
            SELECT c.id, c.custrecord_certification AS cert_id,
                   l.name AS cert_name, c.custrecord_certified_date AS cert_date
            FROM CUSTOMRECORD_CUSTOMER_CERTIFICATION c
            LEFT JOIN CUSTOMLIST_CERTIFICATION_LEVELS l ON c.custrecord_certification = l.id
            WHERE c.custrecord_certified_customer = {cid} AND c.isinactive = 'F'
            """
        )

        classes = self._safe_query(
            f"""
            SELECT t.id AS tran_id, t.tranid, t.trandate, t.status AS tran_status,
                   tl.item, i.fullname AS item_name, i.custitem_start_date AS start_date,
                   i.custitem_end_date AS end_date, i.custitem_itemclasscode AS class_code,
                   i.custitem_itemclasscity AS city, i.custitem_itemclassstate AS state
            FROM transaction t
            JOIN transactionline tl ON t.id = tl.transaction
            JOIN item i ON tl.item = i.id
            WHERE t.entity = {cid}
              AND t.type IN ('CustInvc', 'CashSale')
              AND i.custitem_itemclasscode IS NOT NULL
              AND i.custitem_start_date IS NOT NULL
            ORDER BY t.trandate DESC
            """
        )

        transactions = self._safe_query(
            f"""
            SELECT id, tranid, trandate, type, foreigntotal, status, memo
            FROM transaction
            WHERE entity = {cid}
            ORDER BY trandate DESC
            """
        )

        pei = self._safe_query(
            f"""
            SELECT id, name, custrecord_message AS message, custrecord_blocking_message AS is_blocking
            FROM CUSTOMRECORD_PEI
            WHERE custrecord_customer = {cid} AND isinactive = 'F'
            """
        )

        messages = self._safe_query(
            f"""
            SELECT id, authoremail, recipientemail, subject, messagedate, incoming
            FROM message
            WHERE entity = {cid} OR recipient = {cid}
            """
        )

        notes = self._safe_query(
            f"""
            SELECT id, title, note, notedate
            FROM CustomerNote
            WHERE entity = {cid}
            """
        )

        subscriptions = self._safe_query(
            f"""
            SELECT subscription, status
            FROM CustomerSubscriptions
            WHERE customer = {cid}
            """
        )

        bank_accounts = self._safe_query(
            f"""
            SELECT id, name, custrecord_2663_entity_bank_type AS bank_type
            FROM CUSTOMRECORD_2663_ENTITY_BANK_DETAILS
            WHERE custrecord_2663_parent_customer = {cid}
            """
        )

        role_mappings: list[dict[str, str]] = []
        for map_type, table_name in MAP_TABLES:
            mrows = self._safe_query(f"SELECT mapone, maptwo FROM {table_name} WHERE mapone = {cid}")
            for mr in mrows:
                if mr.get("maptwo") is not None:
                    role_mappings.append({"map_type": map_type, "target_id": str(mr["maptwo"])})

        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        valid_classes = [c for c in classes if c.get("tran_status") != "V"]

        record["addresses"] = addr_rows
        record["related_360"] = {
            "licenses": licenses,
            "certifications": certifications,
            "classes": [
                {**c, "is_future": str(c.get("start_date") or "")[:10] >= now_str}
                for c in valid_classes
            ],
            "transactions": transactions,
            "pei": pei,
            "messages": messages,
            "notes": notes,
            "subscriptions": subscriptions,
            "bank_accounts": bank_accounts,
            "role_mappings": role_mappings,
        }
        return record
