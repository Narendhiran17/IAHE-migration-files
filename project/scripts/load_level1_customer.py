"""
Load Level 1 (core.customers + core.customer_addresses + Lookup Tables)
from live NetSuite ODBC for 1 Customer (default: NS ID 167).
"""
import argparse
import uuid
from decimal import Decimal

from sqlalchemy import select

from app.config.settings import get_settings
from app.connectors.netsuite.odbc_client import NetSuiteODBCClient
from app.connectors.postgres.session import get_session_factory, get_voided_session_factory
from app.extraction.customer_extractor import CustomerExtractor
from app.migration.customer_initial_migrator import CustomerInitialMigrator
from app.transformation.customer_transformer import parse_ns_bool
from app.validation.reconciliation import CustomerReconciliationService
from database.schemas.models import (
    CoreCustomer,
    CoreNsCustomList,
    CoreNsEntityStatus,
    MigrationRun,
)

LEVEL1_COLUMNS = (
    "id, entityid, externalid, isperson, isinactive, salutation, firstname, middlename, "
    "lastname, companyname, altname, custentity_nickname, custentity_professional_title, "
    "title, custentity_ui_id_number, custentity_license_notes, email, altemail, "
    "custentity_bad_email_address, custentity_unsubscribed_email, phone, mobilephone, "
    "homephone, altphone, fax, custentity_website, url, entitystatus, stage, "
    "custentity_is_customer_therapist, category, territory, salesrep, subsidiary, "
    "parent, toplevelparent, custentity_gender, custentity_preferred_pronoun, "
    "custentity_birth_date, custentity_graduationdate, custentity_texting_preference, "
    "custentity_bad_address, custentity_no_postal_promotions, custentity_iahp_listing_status, "
    "custentity_iahp_membership_end_date, custentity_iahe_iahp_auto_renew, "
    "custentity_name_source, custentity_curriculum_removal, "
    "custentity_seminar_location_preference, overduebalancesearch, comments, "
    "datelead, dateprospect, dateconversion, dateclosed, datecreated, lastmodifieddate"
)


def _safe_query(ns: NetSuiteODBCClient, sql: str):
    try:
        return ns.execute_query(sql)
    except Exception:
        return []


def _upsert_custom_list(session, list_type: str, ns_val_id, label_map: dict[int, str]) -> int | None:
    if ns_val_id is None:
        return None
    vid = int(ns_val_id)
    row = session.execute(
        select(CoreNsCustomList).where(
            CoreNsCustomList.list_type == list_type,
            CoreNsCustomList.netsuite_value_id == vid,
        )
    ).scalar_one_or_none()
    if row is None:
        row = CoreNsCustomList(
            list_type=list_type,
            netsuite_value_id=vid,
            name=label_map.get(vid, f"{list_type}_{vid}"),
        )
        session.add(row)
        session.flush()
    return row.id


def main() -> None:
    parser = argparse.ArgumentParser(description="Load Level 1 core.customers for 1 NetSuite customer")
    parser.add_argument("--customer-id", type=int, default=167)
    args = parser.parse_args()

    settings = get_settings()
    SessionLocal = get_session_factory()
    VoidedSessionLocal = get_voided_session_factory()

    with NetSuiteODBCClient(settings=settings) as ns:
        rows = ns.execute_query(f"SELECT {LEVEL1_COLUMNS} FROM customer WHERE id = {int(args.customer_id)}")
        if not rows:
            print(f"Customer {args.customer_id} not found.")
            return
        raw = dict(rows[0])

        raw["addresses"] = _safe_query(
            ns,
            f"""
            SELECT ab.addressbookaddress AS addressbookid, ab.defaultbilling, ab.defaultshipping,
                   a.addr1, a.addr2, a.city, a.state, a.zip, a.country
            FROM customeraddressbook ab
            JOIN customeraddressbookentityaddress a ON ab.addressbookaddress = a.nkey
            WHERE ab.entity = {int(args.customer_id)}
            """,
        )

        # Fetch lookup labels from NetSuite
        statuses = {int(r["key"]): r["name"] for r in _safe_query(ns, "SELECT key, name FROM EntityStatus")}
        genders = {1: "Male", 2: "Female"}
        therapist_statuses = {
            int(r["id"]): r["name"]
            for r in _safe_query(ns, "SELECT id, name FROM CUSTOMLIST_THERAPIST_STATUS_LIST")
        }
        pronouns = {
            int(r["id"]): r["name"]
            for r in _safe_query(ns, "SELECT id, name FROM CUSTOMLIST_PRONOUNS")
        }
        texting_prefs = {
            int(r["id"]): r["name"]
            for r in _safe_query(ns, "SELECT id, name FROM CUSTOMLIST_TEXTING")
        }
        iahp_statuses = {
            int(r["id"]): r["name"]
            for r in _safe_query(ns, "SELECT id, name FROM CUSTOMLIST_IAHP_LISTING_OPTIONS")
        }

    is_cust_inactive = parse_ns_bool(raw.get("isinactive"), False)
    target_factory = VoidedSessionLocal if is_cust_inactive else SessionLocal
    target_db_name = settings.postgres_voided_db if is_cust_inactive else settings.postgres_db

    run_id = uuid.uuid4()
    migrator = CustomerInitialMigrator(target_factory, CustomerExtractor(backend=None))
    with target_factory() as s:
        with s.begin():
            run_row = MigrationRun(run_id=run_id, run_type="LEVEL1_CUSTOMER", entity_type="customer", status="RUNNING")
            s.add(run_row)
            s.flush()

            loaded, unchanged, failed = migrator._process_batch(s, [raw], run_id)

            core_cust = s.execute(
                select(CoreCustomer).where(CoreCustomer.netsuite_id == str(raw["id"]))
            ).scalar_one()

            # Resolve & link Lookup FKs
            if raw.get("entitystatus") is not None:
                es_id = int(raw["entitystatus"])
                es_row = s.get(CoreNsEntityStatus, es_id)
                if es_row is None:
                    es_row = CoreNsEntityStatus(id=es_id, name=statuses.get(es_id, f"Status_{es_id}"))
                    s.add(es_row)
                    s.flush()
                core_cust.entity_status_id = es_id

            core_cust.therapist_status_id = _upsert_custom_list(
                s, "therapist_status", raw.get("custentity_is_customer_therapist"), therapist_statuses
            )
            core_cust.preferred_pronoun_id = _upsert_custom_list(
                s, "pronoun", raw.get("custentity_preferred_pronoun"), pronouns
            )
            core_cust.texting_preference_id = _upsert_custom_list(
                s, "texting", raw.get("custentity_texting_preference"), texting_prefs
            )
            core_cust.iahp_listing_status_id = _upsert_custom_list(
                s, "iahp_listing", raw.get("custentity_iahp_listing_status"), iahp_statuses
            )

            run_row.status = "COMPLETED"
            run_row.records_extracted = 1
            run_row.records_loaded = loaded
            run_row.records_failed = failed

            ovd = Decimal(str(raw.get("overduebalancesearch") or 0))
            recon = CustomerReconciliationService().reconcile_run(
                s, run_id=run_id, source_count=1, source_overdue_total=ovd
            )

    print(f"Level 1 Loaded NS ID: {raw['id']} -> {target_db_name} | Addresses: {len(raw['addresses'])} | Recon: {recon['status']}")


if __name__ == "__main__":
    main()
