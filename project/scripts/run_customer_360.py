"""
Load a complete Customer 360 record from live NetSuite ODBC into all normalized
core.customer_* PostgreSQL tables so every UI section is stored in its own table.
"""
import argparse
import json
import uuid
from decimal import Decimal

from sqlalchemy import delete, select

from app.config.settings import get_settings
from app.connectors.netsuite.odbc_client import NetSuiteODBCClient
from app.connectors.postgres.session import get_session_factory
from app.extraction.customer_360_extractor import Customer360Extractor
from app.extraction.customer_extractor import CustomerExtractor
from app.migration.customer_initial_migrator import CustomerInitialMigrator
from app.transformation.customer_transformer import parse_decimal, parse_ns_bool, parse_ns_datetime
from app.validation.reconciliation import CustomerReconciliationService
from database.schemas.models import (
    CoreCustomer,
    CoreCustomerAffiliation,
    CoreCustomerBankAccount,
    CoreCustomerCertification,
    CoreCustomerClass,
    CoreCustomerFinancial,
    CoreCustomerLicense,
    CoreCustomerMarketing,
    CoreCustomerMessage,
    CoreCustomerNote,
    CoreCustomerPei,
    CoreCustomerPortalAccess,
    CoreCustomerPreference,
    CoreCustomerQualification,
    CoreCustomerRoleMapping,
    CoreCustomerTransaction,
    MigrationRun,
)


def _json_safe(obj):
    return json.loads(json.dumps(obj, default=str))


def persist_normalized_360_sections(session, core_cust: CoreCustomer, raw: dict) -> dict[str, int]:
    cid = core_cust.id
    rel = raw["related_360"]

    # 1:1 section tables (replace or upsert cleanly)
    for model_cls in (
        CoreCustomerFinancial,
        CoreCustomerQualification,
        CoreCustomerMarketing,
        CoreCustomerPortalAccess,
        CoreCustomerAffiliation,
        CoreCustomerPreference,
    ):
        session.execute(delete(model_cls).where(model_cls.customer_id == cid))

    session.add(
        CoreCustomerFinancial(
            customer_id=cid,
            currency_id=raw.get("currency"),
            balance_search=parse_decimal(raw.get("balancesearch")),
            overdue_balance_search=parse_decimal(raw.get("overduebalancesearch")),
            deposit_balance_search=parse_decimal(raw.get("depositbalancesearch")),
            unbilled_orders_search=parse_decimal(raw.get("unbilledorderssearch")),
            days_overdue=raw.get("daysoverduesearch"),
            credit_limit=parse_decimal(raw.get("creditlimit")) if raw.get("creditlimit") is not None else None,
            credit_hold_override=str(raw.get("creditholdoverride")) if raw.get("creditholdoverride") else None,
            on_credit_hold=str(raw.get("oncredithold")) if raw.get("oncredithold") else None,
            terms_id=raw.get("terms"),
            price_level_id=raw.get("pricelevel"),
            taxable=parse_ns_bool(raw.get("taxable")) if raw.get("taxable") is not None else None,
            tax_exempt=str(raw.get("taxexempt")) if raw.get("taxexempt") else None,
            teacher_finance_req=raw.get("custentity_teacher_finance_req"),
            teacher_pay_notes=raw.get("custentity_teacher_pay_notes"),
        )
    )

    cert_dates = {
        k: str(raw[k])[:10]
        for k in raw
        if k.startswith("custentity_") and ("_cert_" in k or "_certificate_" in k) and raw[k] is not None
    }
    session.add(
        CoreCustomerQualification(
            customer_id=cid,
            levels_taught=raw.get("custentity_levels_taught"),
            old_bi_classes_taught=raw.get("custentity_old_bi_classes_taught"),
            old_ui_classes_taught=raw.get("custentity_old_ui_classes_taught"),
            year_first_taught=parse_ns_datetime(raw.get("custentity_year_first_taught")),
            can_teach_30=parse_ns_bool(raw.get("custentity_can_teach_30"))
            if raw.get("custentity_can_teach_30") is not None
            else None,
            is_customer_therapist=raw.get("custentity_is_customer_therapist"),
            therapist_name=raw.get("custentity_therapist_name"),
            medallion_expiry_date=parse_ns_datetime(raw.get("custentity_medallion_expiry_date")),
            cert_dates_json=cert_dates,
        )
    )

    session.add(
        CoreCustomerMarketing(
            customer_id=cid,
            global_subscription_status=raw.get("globalsubscriptionstatus"),
            unsubscribed_email=parse_ns_bool(raw.get("custentity_unsubscribed_email"))
            if raw.get("custentity_unsubscribed_email") is not None
            else None,
            bad_email_address=parse_ns_bool(raw.get("custentity_bad_email_address"))
            if raw.get("custentity_bad_email_address") is not None
            else None,
            no_postal_promotions=parse_ns_bool(raw.get("custentity_no_postal_promotions"))
            if raw.get("custentity_no_postal_promotions") is not None
            else None,
            bi_opt_out_upledger_only=parse_ns_bool(raw.get("custentity_bi_opt_out_upledger_only"))
            if raw.get("custentity_bi_opt_out_upledger_only") is not None
            else None,
            ui_opt_out_barral_only=parse_ns_bool(raw.get("custentity_ui_opt_out_barral_only"))
            if raw.get("custentity_ui_opt_out_barral_only") is not None
            else None,
            holiday_card=str(raw.get("custentity_holiday_card")) if raw.get("custentity_holiday_card") else None,
            hear_about_us_id=raw.get("custentity_hear_about_us"),
            name_source=raw.get("custentity_name_source"),
            lead_source_id=raw.get("leadsource"),
            subscriptions_json=_json_safe(rel["subscriptions"]),
        )
    )

    session.add(
        CoreCustomerPortalAccess(
            customer_id=cid,
            give_access=parse_ns_bool(raw.get("giveaccess")) if raw.get("giveaccess") is not None else None,
            visits=raw.get("visits"),
            first_visit=parse_ns_datetime(raw.get("firstvisit")),
            last_visit=parse_ns_datetime(raw.get("lastvisit")),
            last_page_visited=raw.get("lastpagevisited"),
            referrer=raw.get("referrer"),
            web_lead=str(raw.get("weblead")) if raw.get("weblead") else None,
        )
    )

    contract_dates = {
        k: str(raw[k])[:10]
        for k in raw
        if ("_contr_" in k or "_contract_" in k) and raw[k] is not None
    }
    session.add(
        CoreCustomerAffiliation(
            customer_id=cid,
            satellite=raw.get("custentity_satellite"),
            satellite_affiliation=raw.get("custentity_satellite_affiliation"),
            affiliate_mgd_countries=raw.get("custentity_affiliate_mgd_countries"),
            association_member=raw.get("custentity_association_member"),
            iahp_listing_status=raw.get("custentity_iahp_listing_status"),
            iahp_auto_renew=parse_ns_bool(raw.get("custentity_iahe_iahp_auto_renew"))
            if raw.get("custentity_iahe_iahp_auto_renew") is not None
            else None,
            iahp_membership_start=parse_ns_datetime(raw.get("custentity_iahp_membership_start_date")),
            iahp_membership_end=parse_ns_datetime(raw.get("custentity_iahp_membership_end_date")),
            contract_dates_json=contract_dates,
        )
    )

    session.add(
        CoreCustomerPreference(
            customer_id=cid,
            seminar_location_preference=raw.get("custentity_seminar_location_preference"),
            texting_preference=raw.get("custentity_texting_preference"),
            email_preference=str(raw.get("emailpreference")) if raw.get("emailpreference") else None,
            spoken_languages=raw.get("custentity_spoken_languages"),
            written_languages=raw.get("custentity_written_languages"),
            meeting_sites_json=[],
        )
    )

    # 1:N child tables
    for model_cls in (
        CoreCustomerPei,
        CoreCustomerLicense,
        CoreCustomerCertification,
        CoreCustomerRoleMapping,
        CoreCustomerBankAccount,
        CoreCustomerTransaction,
        CoreCustomerClass,
        CoreCustomerNote,
        CoreCustomerMessage,
    ):
        session.execute(delete(model_cls).where(model_cls.customer_id == cid))

    for p in rel["pei"]:
        session.add(
            CoreCustomerPei(
                customer_id=cid,
                netsuite_pei_id=str(p["id"]),
                name=p.get("name"),
                message=p.get("message"),
                is_blocking=parse_ns_bool(p.get("is_blocking"), False),
            )
        )

    for lic in rel["licenses"]:
        session.add(
            CoreCustomerLicense(
                customer_id=cid,
                netsuite_license_id=str(lic["id"]),
                license_number=lic.get("license_number"),
                state_code=lic.get("state_code"),
                expire_date=str(lic.get("expire_date"))[:10] if lic.get("expire_date") else None,
                prof_category_id=str(lic.get("prof_category_id")) if lic.get("prof_category_id") else None,
                license_notes=raw.get("custentity_license_notes"),
            )
        )

    for cert in rel["certifications"]:
        session.add(
            CoreCustomerCertification(
                customer_id=cid,
                netsuite_cert_record_id=str(cert["id"]),
                cert_id=str(cert.get("cert_id")) if cert.get("cert_id") else None,
                cert_name=cert.get("cert_name"),
                cert_date=str(cert.get("cert_date"))[:10] if cert.get("cert_date") else None,
            )
        )

    seen_rm = set()
    for rm in rel["role_mappings"]:
        key = (rm["map_type"], rm["target_id"])
        if key not in seen_rm:
            seen_rm.add(key)
            session.add(CoreCustomerRoleMapping(customer_id=cid, map_type=rm["map_type"], target_id=rm["target_id"]))

    for b in rel["bank_accounts"]:
        session.add(
            CoreCustomerBankAccount(
                customer_id=cid,
                netsuite_bank_id=str(b["id"]),
                bank_name=b.get("name"),
                details_json=_json_safe(b),
            )
        )

    for tx in rel["transactions"]:
        session.add(
            CoreCustomerTransaction(
                customer_id=cid,
                netsuite_transaction_id=str(tx["id"]),
                tran_id_display=tx.get("tranid"),
                tran_date=str(tx.get("trandate"))[:10] if tx.get("trandate") else None,
                tran_type=tx.get("type"),
                foreign_total=parse_decimal(tx.get("foreigntotal")),
                status=tx.get("status"),
                memo=tx.get("memo"),
            )
        )

    seen_cls = set()
    for cl in rel["classes"]:
        key = (str(cl["tran_id"]), str(cl["item"]))
        if key not in seen_cls:
            seen_cls.add(key)
            session.add(
                CoreCustomerClass(
                    customer_id=cid,
                    netsuite_tran_id=str(cl["tran_id"]),
                    item_id=str(cl["item"]),
                    tran_id_display=cl.get("tranid"),
                    tran_date=str(cl.get("trandate"))[:10] if cl.get("trandate") else None,
                    class_code=(cl.get("class_code") or "").strip(),
                    item_name=cl.get("item_name"),
                    start_date=str(cl.get("start_date"))[:10] if cl.get("start_date") else None,
                    end_date=str(cl.get("end_date"))[:10] if cl.get("end_date") else None,
                    city=cl.get("city"),
                    state=cl.get("state"),
                    is_future=bool(cl.get("is_future")),
                )
            )

    for n in rel["notes"]:
        session.add(
            CoreCustomerNote(
                customer_id=cid,
                source_table="CustomerNote",
                netsuite_note_id=str(n["id"]),
                title=n.get("title"),
                note_text=n.get("note"),
                note_date=str(n.get("notedate")) if n.get("notedate") else None,
            )
        )

    for m in rel["messages"]:
        session.add(
            CoreCustomerMessage(
                customer_id=cid,
                netsuite_message_id=str(m["id"]),
                subject=m.get("subject"),
                author_email=m.get("authoremail"),
                recipient_email=m.get("recipientemail"),
                message_date=str(m.get("messagedate")) if m.get("messagedate") else None,
                incoming=str(m.get("incoming")) if m.get("incoming") is not None else None,
            )
        )

    return {
        "pei": len(rel["pei"]),
        "licenses": len(rel["licenses"]),
        "certifications": len(rel["certifications"]),
        "role_mappings": len(seen_rm),
        "bank_accounts": len(rel["bank_accounts"]),
        "transactions": len(rel["transactions"]),
        "classes": len(seen_cls),
        "notes": len(rel["notes"]),
        "messages": len(rel["messages"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Load 1 Customer 360 record into normalized core.customer_* tables")
    parser.add_argument("--customer-id", type=int, default=167)
    args = parser.parse_args()

    settings = get_settings()
    SessionLocal = get_session_factory()

    with NetSuiteODBCClient(settings=settings) as ns:
        record = Customer360Extractor(ns).fetch_customer_360(args.customer_id)

    if not record:
        print(f"Customer ID {args.customer_id} not found.")
        return

    run_id = uuid.uuid4()
    migrator = CustomerInitialMigrator(SessionLocal, CustomerExtractor(backend=None))
    with SessionLocal() as s:
        with s.begin():
            run_row = MigrationRun(run_id=run_id, run_type="CUSTOMER_360_NORMALIZED", entity_type="customer", status="RUNNING")
            s.add(run_row)
            s.flush()
            loaded, unchanged, failed = migrator._process_batch(s, [record], run_id)

            core_cust = s.execute(
                select(CoreCustomer).where(CoreCustomer.netsuite_id == str(record["id"]))
            ).scalar_one()
            counts = persist_normalized_360_sections(s, core_cust, record)

            run_row.status = "COMPLETED"
            run_row.records_extracted = 1
            run_row.records_loaded = loaded
            run_row.records_failed = failed

            bal = Decimal(str(record.get("balancesearch") or 0))
            ovd = Decimal(str(record.get("overduebalancesearch") or 0))
            recon = CustomerReconciliationService().reconcile_run(
                s,
                run_id=run_id,
                source_count=1,
                source_balance_total=bal,
                source_overdue_total=ovd,
            )

    print(f"Customer 360 Normalized Load Complete (NS ID: {record['id']}):")
    print(f"  Reconciliation: {recon['status']} | Section counts: {counts}")


if __name__ == "__main__":
    main()
