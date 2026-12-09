"""
Load all Level 2 Related List tables (linked via customer_id FK -> core.customers.id)
from live NetSuite ODBC for 1 Customer (default: NS ID 167).
"""
from datetime import date
import argparse

from sqlalchemy import delete, select

from app.config.settings import get_settings
from app.connectors.netsuite.odbc_client import NetSuiteODBCClient
from app.connectors.postgres.session import get_session_factory, get_voided_session_factory
from app.transformation.customer_transformer import parse_decimal, parse_ns_bool, parse_ns_datetime
from database.schemas.models import (
    CoreCustomer,
    CoreCustomerAffiliation,
    CoreCustomerBankCredit,
    CoreCustomerBankDebit,
    CoreCustomerCertCklist,
    CoreCustomerCustomField,
    CoreCustomerFinancial,
    CoreCustomerGeneral,
    CoreCustomerInfo,
    CoreCustomerLicense,
    CoreCustomerMarketing,
    CoreCustomerMeetingSite,
    CoreCustomerPei,
    CoreCustomerPortalAccess,
    CoreCustomerQualification,
    CoreCustomerSales,
    CoreCustomerStaffQualification,
    CoreCustomerTranslation,
    CoreCustomerWorkflow,
)

L2_CUSTOMER_COLS = (
    "id, category, subsidiary, parent, toplevelparent, datelead, dateprospect, dateconversion, dateclosed, "
    "custentity_gender, custentity_birth_date, "
    "salesrep, territory, buyingreason, buyingtimeframe, salesreadiness, estimatedbudget, "
    "isbudgetapproved, probability, firstorderdate, lastorderdate, firstsaledate, lastsaledate, "
    "custentity_emergency_contact_info, custentity_family_personal, custentity_diagnosis, "
    "custentity_parent_or_guardian_first, custentity_parent_or_guardian_last, "
    "custentity_authored_articles, custentity_authored_book, custentity_products_i_recommend, "
    "custentity_professional_category, custentity_professional_specialty, custentity_professional_title, defaultbillingaddress, "
    "title, printoncheckas, altphone, altemail, "
    "comments, datecreated, image, emailpreference, emailtransactions, printtransactions, faxtransactions, altname, "
    "currency, receivablesaccount, defaultbankaccount, overridecurrencyformat, displaysymbol, "
    "vatregnumber, accountnumber, terms, creditlimit, creditholdoverride, "
    "balancesearch, consolbalancesearch, overduebalancesearch, consoloverduebalancesearch, "
    "daysoverduesearch, consoldaysoverduesearch, depositbalancesearch, consoldepositbalancesearch, "
    "unbilledorderssearch, consolunbilledorderssearch, "
    "pricelevel, prefccprocessor, shipcomplete, taxable, taxitem, resalenumber, startdate, enddate, "
    "reminderdays, shippingitem, shippingcarrier, partner, "
    "thirdpartyacct, thirdpartyzipcode, thirdpartycountry, thirdpartycarrier, "
    "custentity_therapist_name, custentity_therapy_program_role, custentity_medallion_expiry_date, "
    "custentity_developed_bi_curric, custentity_cs_certified_by_satellite, custentity_lccho_handson_passed, "
    "custentity_rec_to_ta_by_instructor, custentity_teaching_assistant, custentity_certqual_ta, "
    "custentity_study_group_leader, custentity_speaker_vm, custentity_recommended_presenter, "
    "custentity_presenter, custentity_certified_presenter, custentity_certification_examiner, "
    "custentity_teacher, custentitysponsor, custentity_mentor, custentity_no_class_add_emails, "
    "custentity_old_ui_classes_taught, custentity_old_bi_classes_taught, "
    "custentity_teacher_vase_stones_notes, custentity_teacher_pay_notes, "
    "custentity_levels_taught, custentity_can_teach_30, "
    "globalsubscriptionstatus, unsubscribe, leadsource, campaignevent, custentity_hear_about_us, "
    "custentity_bi_opt_out_upledger_only, custentity_ui_opt_out_barral_only, "
    "giveaccess, visits, firstvisit, lastvisit, lastpagevisited, referrer, clickstream, weblead, "
    "assignedwebsite, sourcewebsite, "
    "custentity1, custentity_demo_type, custentity_lanyard_pin, custentity_olvnotes, "
    "custentity_olv_cscorepak_access_date, custentity_olv_vmcorepak_access_date, "
    "custentity_me_sc_surcharge_exempted, custentity_epp_rep, custentity_local_no_per_diem, "
    "custentity_free_ns1_drawing_entry, custentity_free_vm1_drawing_entry, custentitycsm_2009_drawing, "
    "custentity_fp_sp_contact_id, "
    "custentity_satellite, custentity_satellite_affiliation, custentity_affiliate_mgd_countries, "
    "custentity_association_member, custentity_iahp_membership_start_date, "
    "custentity_anniversary_bi, custentity_anniversary_uii, custentity_promotional_sponsor, "
    "custentity_spoken_languages, custentity_written_languages, "
    "custentity_apprentice_applicant, custentity_apprentice_approved, custentity_additional_certifications, "
    "custentity_course_available, custentity_course_prospect, "
    "custentity_2663_direct_debit, custentity_9572_dd_file_format, "
    "custentity_2663_customer_refund, custentity_2663_email_address_notif, custentity_9572_custref_file_format"
)


def _safe(ns: NetSuiteODBCClient, sql: str):
    try:
        return ns.execute_query(sql)
    except Exception:
        return []


def _to_date(val):
    dt = parse_ns_datetime(val)
    return dt.date() if dt else None


def _ensure_voided_parents(vs, src_cust: CoreCustomer) -> CoreCustomer:
    vc = vs.execute(select(CoreCustomer).where(CoreCustomer.netsuite_id == src_cust.netsuite_id)).scalar_one_or_none()
    if vc is None:
        vc = CoreCustomer(
            netsuite_id=src_cust.netsuite_id,
            netsuite_entity_id=src_cust.netsuite_entity_id,
            customer_type=src_cust.customer_type,
            is_person=src_cust.is_person,
            is_inactive=src_cust.is_inactive,
            is_deleted=src_cust.is_deleted,
            display_name=src_cust.display_name,
            email=src_cust.email,
            payload_hash=src_cust.payload_hash,
        )
        vs.add(vc)
        vs.flush()
    for cls, fk_attr in (
        (CoreCustomerSales, "sales_id"),
        (CoreCustomerGeneral, "general_id"),
        (CoreCustomerInfo, "info_id"),
        (CoreCustomerFinancial, "financial_id"),
        (CoreCustomerStaffQualification, "staff_qual_id"),
        (CoreCustomerMarketing, "marketing_id"),
        (CoreCustomerPortalAccess, "access_id"),
        (CoreCustomerCustomField, "custom_id"),
        (CoreCustomerAffiliation, "affiliation_id"),
        (CoreCustomerTranslation, "translation_id"),
        (CoreCustomerQualification, "qualification_id"),
        (CoreCustomerCertCklist, "cert_cklist_id"),
    ):
        obj = vs.execute(select(cls).where(cls.customer_id == vc.id)).scalar_one_or_none()
        if obj is None:
            obj = cls(customer_id=vc.id)
            vs.add(obj)
            vs.flush()
        setattr(vc, fk_attr, obj.id)
    for cls in (CoreCustomerPei, CoreCustomerLicense, CoreCustomerMeetingSite):
        vs.execute(delete(cls).where(cls.customer_id == vc.id))
    return vc


def _resolve_csv(val, lookup: dict[int, str]) -> str | None:
    if val is None or str(val).strip() == "":
        return None
    parts = [p.strip() for p in str(val).split(",") if p.strip()]
    out = [lookup.get(int(p), p) if p.lstrip("-").isdigit() else p for p in parts]
    return ", ".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load Level 2 Related Lists for 1 NetSuite customer")
    parser.add_argument("--customer-id", type=int, default=167)
    args = parser.parse_args()
    cid_ns = int(args.customer_id)

    settings = get_settings()
    SessionLocal = get_session_factory()
    VoidedSessionLocal = get_voided_session_factory()

    with NetSuiteODBCClient(settings=settings) as ns:
        rows = ns.execute_query(f"SELECT {L2_CUSTOMER_COLS} FROM customer WHERE id = {cid_ns}")
        if not rows:
            print(f"Customer {cid_ns} not found in NetSuite.")
            return
        raw = dict(rows[0])

        currencies = {int(r["id"]): r["symbol"] for r in _safe(ns, "SELECT id, symbol FROM Currency")}
        prof_cats = {int(r["id"]): r["name"] for r in _safe(ns, "SELECT id, name FROM CUSTOMLIST3")}
        curricula = {int(r["id"]): r["name"] for r in _safe(ns, "SELECT id, name FROM CUSTOMLIST10")}
        price_levels = {int(r["id"]): r["name"] for r in _safe(ns, "SELECT id, name FROM priceLevel")}
        ship_items = {int(r["id"]): (r.get("displayname") or r.get("itemid") or r.get("name")) for r in _safe(ns, "SELECT id, itemid, displayname FROM item WHERE id = " + str(int(raw["shippingitem"])))} if raw.get("shippingitem") else {}
        if raw.get("shippingitem") and int(raw["shippingitem"]) not in ship_items:
            ship_items = {int(r["id"]): (r.get("displayname") or r.get("name") or r.get("itemid")) for r in _safe(ns, f"SELECT id, name FROM shipItem WHERE id = {int(raw['shippingitem'])}")}
        open_tx = _safe(ns, f"SELECT duedate, trandate, foreignamountunpaid FROM transaction WHERE entity = {cid_ns} AND foreignamountunpaid <> 0")
        ls_rows = _safe(ns, f"SELECT title FROM campaign WHERE id = {int(raw['leadsource'])}") if raw.get("leadsource") is not None else []
        ce_rows = _safe(ns, f"SELECT description FROM campaignEvent WHERE id = {int(raw['campaignevent'])}") if raw.get("campaignevent") is not None else []
        cust_state_rows = _safe(ns, f"SELECT state FROM EntityAddress WHERE nkey = {int(raw['defaultbillingaddress'])}") if raw.get("defaultbillingaddress") else []
        cust_state = cust_state_rows[0]["state"] if cust_state_rows else None
        pei_rows = _safe(ns, f"SELECT p.id, p.name, p.owner, e.entityid AS owner_name, p.custrecord_message, p.custrecord_blocking_message, p.custrecord_curriculum, p.custrecord_seminar, si.fullname AS seminar_name, p.custrecord_pei_date_last_class, p.isinactive FROM CUSTOMRECORD_PEI p LEFT JOIN employee e ON p.owner = e.id LEFT JOIN item si ON p.custrecord_seminar = si.id WHERE p.custrecord_customer = {cid_ns}")
        if not pei_rows:
            pei_rows = _safe(ns, f"SELECT id, name, owner, custrecord_message, custrecord_blocking_message, custrecord_curriculum, custrecord_seminar, custrecord_pei_date_last_class, isinactive FROM CUSTOMRECORD_PEI WHERE custrecord_customer = {cid_ns}")
        lic_rows = _safe(ns, f"SELECT l.id, l.custrecord_gs_license_number, l.custrecord_gs_state, s.shortname AS state_code, s.fullname AS state_name, l.custrecord_gs_expire_date, l.custrecord_gs_professional_category, l.isinactive FROM CUSTOMRECORD_GS_LICENSE_INFORMATION l LEFT JOIN state s ON l.custrecord_gs_state = s.id WHERE l.custrecord_gs_customer = {cid_ns}")
        mtg_rows = _safe(ns, f"SELECT id, name, custrecord_meeting_site, custrecord_av_mtg_site_details, custrecord_catering_availability, custrecord_display_area, custrecord_display_table_avail, custrecord_mtg_site_rates, custrecord_parking, custrecord_room_sizes_mtg_site_details, custrecord_scheduling_criteria_mtgsite, custrecord_tx_table_avail_mtg_site, isinactive FROM CUSTOMRECORD_MEETING_SITE_DETAILS WHERE custrecord_customer_mtg_site_details = {cid_ns}")
        cert_cnt = len(_safe(ns, f"SELECT id FROM CUSTOMRECORD_CUSTOMER_CERTIFICATION WHERE custrecord_certified_customer = {cid_ns}"))
        sys_rows = _safe(ns, f"SELECT TOP 50 recordid, field, oldvalue, newvalue, context, date FROM SystemNote WHERE recordtypeid = -2 AND recordid = {cid_ns} ORDER BY date DESC")
        is_vendor = bool(_safe(ns, f"SELECT id FROM vendor WHERE id = {cid_ns}"))
        bank_rows = _safe(ns, f"SELECT id, custrecord_2663_entity_bank_type, custrecord_2663_entity_bank_name, custrecord_2663_entity_acct_name, custrecord_2663_entity_acct_no, custrecord_2663_entity_bank_code, custrecord_2663_entity_branch_name, custrecord_2663_entity_bic, custrecord_2663_entity_country FROM CUSTOMRECORD_2663_ENTITY_BANK_DETAILS WHERE custrecord_2663_parent_customer = {cid_ns}")

    with SessionLocal() as s, VoidedSessionLocal() as vs:
        with s.begin(), vs.begin():
            cust = s.execute(select(CoreCustomer).where(CoreCustomer.netsuite_id == str(cid_ns))).scalar_one_or_none()
            if cust is None:
                raise RuntimeError(f"Level 1 customer {cid_ns} missing in core.customers. Run load_level1_customer.py first.")
            cid = cust.id
            vcust = _ensure_voided_parents(vs, cust)
            vcid = vcust.id

            for cls in (
                CoreCustomerPei, CoreCustomerSales, CoreCustomerGeneral, CoreCustomerInfo, CoreCustomerLicense,
                CoreCustomerFinancial, CoreCustomerStaffQualification, CoreCustomerMarketing,
                CoreCustomerPortalAccess, CoreCustomerCustomField, CoreCustomerAffiliation,
                CoreCustomerMeetingSite, CoreCustomerTranslation, CoreCustomerQualification,
                CoreCustomerWorkflow, CoreCustomerCertCklist, CoreCustomerBankDebit,
                CoreCustomerBankCredit,
            ):
                s.execute(delete(cls).where(cls.customer_id == cid))

            sales_obj = CoreCustomerSales(
                customer_id=cid,
                sales_rep_id=raw.get("salesrep"),
                territory_id=raw.get("territory"),
                buying_reason_id=raw.get("buyingreason"),
                buying_timeframe_id=raw.get("buyingtimeframe"),
                sales_readiness_id=raw.get("salesreadiness"),
                estimated_budget=parse_decimal(raw.get("estimatedbudget")) if raw.get("estimatedbudget") is not None else None,
                is_budget_approved=parse_ns_bool(raw.get("isbudgetapproved")) if raw.get("isbudgetapproved") is not None else None,
                probability=parse_decimal(raw.get("probability")) if raw.get("probability") is not None else None,
                first_order_date=parse_ns_datetime(raw.get("firstorderdate")),
                last_order_date=parse_ns_datetime(raw.get("lastorderdate")),
                first_sale_date=parse_ns_datetime(raw.get("firstsaledate")),
                last_sale_date=parse_ns_datetime(raw.get("lastsaledate")),
                epp_rep=raw.get("custentity_epp_rep"),
            )
            s.add(sales_obj)

            gen_obj = CoreCustomerGeneral(
                customer_id=cid,
                category_id=raw.get("category"),
                subsidiary_id=raw.get("subsidiary"),
                parent_customer_id=raw.get("parent"),
                top_level_parent_id=raw.get("toplevelparent"),
                date_lead=parse_ns_datetime(raw.get("datelead")),
                date_prospect=parse_ns_datetime(raw.get("dateprospect")),
                date_conversion=parse_ns_datetime(raw.get("dateconversion")),
                date_closed=parse_ns_datetime(raw.get("dateclosed")),
                system_notes_count=len(sys_rows),
            )
            s.add(gen_obj)

            gid = raw.get("custentity_gender")
            info_obj = CoreCustomerInfo(
                customer_id=cid,
                gender_id=gid,
                gender={1: "Male", 2: "Female"}.get(int(gid)) if gid is not None else None,
                birth_date=_to_date(raw.get("custentity_birth_date")),
                category_id=raw.get("category"),
                job_title=raw.get("title"),
                print_on_check_as=raw.get("printoncheckas"),
                alt_phone=raw.get("altphone"),
                alt_email=raw.get("altemail"),
                comments=raw.get("comments"),
                date_created=parse_ns_datetime(raw.get("datecreated")),
                image_id=raw.get("image"),
                email_preference=raw.get("emailpreference"),
                send_tx_email=parse_ns_bool(raw.get("emailtransactions")) if raw.get("emailtransactions") is not None else None,
                send_tx_print=parse_ns_bool(raw.get("printtransactions")) if raw.get("printtransactions") is not None else None,
                send_tx_fax=parse_ns_bool(raw.get("faxtransactions")) if raw.get("faxtransactions") is not None else None,
                other_relationships="Vendor" if is_vendor else None,
                hear_about_us_id=raw.get("custentity_hear_about_us"),
                alt_name=raw.get("altname"),
                emergency_contact_info=raw.get("custentity_emergency_contact_info"),
                family_personal=raw.get("custentity_family_personal"),
                diagnosis=raw.get("custentity_diagnosis"),
                parent_or_guardian_first=raw.get("custentity_parent_or_guardian_first"),
                parent_or_guardian_last=raw.get("custentity_parent_or_guardian_last"),
                authored_articles=parse_ns_bool(raw.get("custentity_authored_articles")) if raw.get("custentity_authored_articles") is not None else None,
                authored_book=parse_ns_bool(raw.get("custentity_authored_book")) if raw.get("custentity_authored_book") is not None else None,
                products_i_recommend=raw.get("custentity_products_i_recommend"),
                professional_category=str(raw["custentity_professional_category"]) if raw.get("custentity_professional_category") is not None else None,
                professional_specialty=str(raw["custentity_professional_specialty"]) if raw.get("custentity_professional_specialty") is not None else None,
            )
            s.add(info_obj)

            curr_id = raw.get("currency")
            bal = parse_decimal(raw.get("balancesearch")) if raw.get("balancesearch") is not None else None
            c_bal = parse_decimal(raw.get("consolbalancesearch")) if raw.get("consolbalancesearch") is not None else None
            ag_cur = ag_30 = ag_60 = ag_90 = ag_ov = parse_decimal("0")
            today = date.today()
            for ot in open_tx:
                amt = parse_decimal(ot.get("foreignamountunpaid")) or parse_decimal("0")
                dd = _to_date(ot.get("duedate")) or _to_date(ot.get("trandate")) or today
                days = (today - dd).days
                if days <= 0:
                    ag_cur += amt
                elif days <= 30:
                    ag_30 += amt
                elif days <= 60:
                    ag_60 += amt
                elif days <= 90:
                    ag_90 += amt
                else:
                    ag_ov += amt
            if bal is not None:
                diff = bal - (ag_cur + ag_30 + ag_60 + ag_90 + ag_ov)
                ag_ov += diff
            rec_acct_id = raw.get("receivablesaccount")
            pl_id = raw.get("pricelevel")
            sh_id = raw.get("shippingitem")
            sc_code = raw.get("shippingcarrier")
            tp_cc = raw.get("thirdpartycountry")
            fin_obj = CoreCustomerFinancial(
                customer_id=cid,
                currency_id=curr_id,
                currency_code=currencies.get(int(curr_id))[:3] if curr_id and int(curr_id) in currencies else None,
                receivables_account_id=rec_acct_id,
                receivables_account="Use System Preference" if rec_acct_id == -10 else (str(rec_acct_id) if rec_acct_id is not None else None),
                default_bank_account_id=raw.get("defaultbankaccount"),
                override_currency_format=parse_ns_bool(raw.get("overridecurrencyformat")) if raw.get("overridecurrencyformat") is not None else None,
                display_symbol=raw.get("displaysymbol"),
                tax_reg_number=raw.get("vatregnumber"),
                account_number=raw.get("accountnumber"),
                terms_id=raw.get("terms"),
                credit_limit=parse_decimal(raw.get("creditlimit")) if raw.get("creditlimit") is not None else None,
                credit_hold=str(raw["creditholdoverride"]) if raw.get("creditholdoverride") is not None else None,
                balance=bal,
                consolidated_balance=c_bal,
                overdue_balance=parse_decimal(raw.get("overduebalancesearch")) if raw.get("overduebalancesearch") is not None else None,
                consolidated_overdue_balance=parse_decimal(raw.get("consoloverduebalancesearch")) if raw.get("consoloverduebalancesearch") is not None else None,
                days_overdue=raw.get("daysoverduesearch"),
                consolidated_days_overdue=raw.get("consoldaysoverduesearch"),
                deposit_balance=parse_decimal(raw.get("depositbalancesearch")) if raw.get("depositbalancesearch") is not None else None,
                consolidated_deposit_balance=parse_decimal(raw.get("consoldepositbalancesearch")) if raw.get("consoldepositbalancesearch") is not None else None,
                unbilled_orders=parse_decimal(raw.get("unbilledorderssearch")) if raw.get("unbilledorderssearch") is not None else None,
                consolidated_unbilled_orders=parse_decimal(raw.get("consolunbilledorderssearch")) if raw.get("consolunbilledorderssearch") is not None else None,
                price_level_id=pl_id,
                price_level=price_levels.get(int(pl_id)) if pl_id is not None else None,
                pref_cc_processor_id=raw.get("prefccprocessor"),
                ship_complete=parse_ns_bool(raw.get("shipcomplete")) if raw.get("shipcomplete") is not None else None,
                taxable=parse_ns_bool(raw.get("taxable")) if raw.get("taxable") is not None else None,
                tax_item_id=raw.get("taxitem"),
                resale_number=raw.get("resalenumber"),
                start_date=_to_date(raw.get("startdate")),
                end_date=_to_date(raw.get("enddate")),
                reminder_days=raw.get("reminderdays"),
                shipping_item_id=sh_id,
                shipping_item=ship_items.get(int(sh_id)) if sh_id is not None else None,
                shipping_carrier=sc_code,
                shipping_carrier_name={"nonups": "FedEx/USPS/More", "ups": "UPS"}.get(sc_code, sc_code),
                partner_id=raw.get("partner"),
                third_party_acct=raw.get("thirdpartyacct"),
                third_party_zip=raw.get("thirdpartyzipcode"),
                third_party_country=tp_cc,
                third_party_country_name={"US": "United States", "CA": "Canada", "GB": "United Kingdom"}.get(tp_cc, tp_cc),
                third_party_carrier=raw.get("thirdpartycarrier"),
                aging_current=ag_cur,
                aging_1_30=ag_30,
                aging_31_60=ag_60,
                aging_61_90=ag_90,
                aging_over_90=ag_ov,
                consolidated_aging_current=ag_cur,
                consolidated_aging_1_30=ag_30,
                consolidated_aging_31_60=ag_60,
                consolidated_aging_61_90=ag_90,
                consolidated_aging_over_90=ag_ov,
            )
            s.add(fin_obj)

            staff_obj = CoreCustomerStaffQualification(
                customer_id=cid,
                therapist_name=raw.get("custentity_therapist_name"),
                therapy_program_role=str(raw["custentity_therapy_program_role"]) if raw.get("custentity_therapy_program_role") is not None else None,
                medallion_expiry_date=_to_date(raw.get("custentity_medallion_expiry_date")),
                developed_bi_curric=parse_ns_bool(raw.get("custentity_developed_bi_curric")) if raw.get("custentity_developed_bi_curric") is not None else None,
                cs_certified_by_satellite=parse_ns_bool(raw.get("custentity_cs_certified_by_satellite")) if raw.get("custentity_cs_certified_by_satellite") is not None else None,
                lccho_handson_passed=parse_ns_bool(raw.get("custentity_lccho_handson_passed")) if raw.get("custentity_lccho_handson_passed") is not None else None,
                lanyard_pin=raw.get("custentity_lanyard_pin"),
                promotional_sponsor=_resolve_csv(raw.get("custentity_promotional_sponsor"), curricula),
                recommend_to_ta=str(raw["custentity_rec_to_ta_by_instructor"]) if raw.get("custentity_rec_to_ta_by_instructor") is not None else None,
                teaching_assistant=_resolve_csv(raw.get("custentity_teaching_assistant"), curricula),
                certified_qual_to_ta=str(raw["custentity_certqual_ta"]) if raw.get("custentity_certqual_ta") is not None else None,
                study_group_leader=_resolve_csv(raw.get("custentity_study_group_leader"), curricula),
                speaker=_resolve_csv(raw.get("custentity_speaker_vm"), curricula),
                recommended_presenter=_resolve_csv(raw.get("custentity_recommended_presenter"), curricula),
                presenter=_resolve_csv(raw.get("custentity_presenter"), curricula),
                certified_presenter=_resolve_csv(raw.get("custentity_certified_presenter"), curricula),
                certification_examiner=str(raw["custentity_certification_examiner"]) if raw.get("custentity_certification_examiner") is not None else None,
                apprentice_applicant=raw.get("custentity_apprentice_applicant"),
                apprentice_approved=raw.get("custentity_apprentice_approved"),
                teacher=_resolve_csv(raw.get("custentity_teacher"), curricula),
                local_no_per_diem=raw.get("custentity_local_no_per_diem"),
                satellite_teacher_affiliation=raw.get("custentity_satellite_affiliation"),
                sponsor=_resolve_csv(raw.get("custentitysponsor"), curricula),
                satellite=raw.get("custentity_satellite"),
                affiliate_managed_countries=raw.get("custentity_affiliate_mgd_countries"),
                mentor=_resolve_csv(raw.get("custentity_mentor"), curricula),
                products_i_recommend=raw.get("custentity_products_i_recommend"),
                no_class_add_emails=str(raw["custentity_no_class_add_emails"]) if raw.get("custentity_no_class_add_emails") is not None else None,
                old_ui_classes_taught=raw.get("custentity_old_ui_classes_taught"),
                old_bi_classes_taught=raw.get("custentity_old_bi_classes_taught"),
                teacher_vase_stones_notes=raw.get("custentity_teacher_vase_stones_notes"),
                teacher_pay_notes=raw.get("custentity_teacher_pay_notes"),
                levels_taught=str(raw["custentity_levels_taught"]) if raw.get("custentity_levels_taught") is not None else None,
                authored_book=parse_ns_bool(raw.get("custentity_authored_book")) if raw.get("custentity_authored_book") is not None else None,
                authored_articles=parse_ns_bool(raw.get("custentity_authored_articles")) if raw.get("custentity_authored_articles") is not None else None,
                can_teach_30=parse_ns_bool(raw.get("custentity_can_teach_30")) if raw.get("custentity_can_teach_30") is not None else None,
            )
            s.add(staff_obj)

            gs_val = raw.get("globalsubscriptionstatus")
            gs_map = {1: "Soft Opt-In", 2: "Soft Opt-Out", 3: "Confirmed Opt-In", 4: "Confirmed Opt-Out"}
            mkt_obj = CoreCustomerMarketing(
                customer_id=cid,
                global_subscription_status=gs_val,
                global_subscription_status_name=gs_map.get(int(gs_val)) if gs_val is not None else None,
                unsubscribe=parse_ns_bool(raw.get("unsubscribe")) if raw.get("unsubscribe") is not None else None,
                lead_source_id=raw.get("leadsource"),
                lead_source=ls_rows[0]["title"] if ls_rows else None,
                campaign_event_id=raw.get("campaignevent"),
                campaign_event=ce_rows[0]["description"] if ce_rows else None,
                hear_about_us_id=raw.get("custentity_hear_about_us"),
                web_lead=str(raw["weblead"]) if raw.get("weblead") is not None else None,
                referrer_1st_visit=raw.get("referrer"),
                clickstream_1st_visit=raw.get("clickstream"),
                visits=raw.get("visits"),
                last_page_visited=raw.get("lastpagevisited"),
                first_visit=parse_ns_datetime(raw.get("firstvisit")),
                last_visit=parse_ns_datetime(raw.get("lastvisit")),
                bi_opt_out_upledger_only=parse_ns_bool(raw.get("custentity_bi_opt_out_upledger_only")) if raw.get("custentity_bi_opt_out_upledger_only") is not None else None,
                ui_opt_out_barral_only=parse_ns_bool(raw.get("custentity_ui_opt_out_barral_only")) if raw.get("custentity_ui_opt_out_barral_only") is not None else None,
                csm_2009_drawing=parse_ns_bool(raw.get("custentitycsm_2009_drawing")) if raw.get("custentitycsm_2009_drawing") is not None else None,
                free_vm1_drawing_entry=parse_ns_bool(raw.get("custentity_free_vm1_drawing_entry")) if raw.get("custentity_free_vm1_drawing_entry") is not None else None,
                free_nm1_drawing_entry=parse_ns_bool(raw.get("custentity_free_ns1_drawing_entry")) if raw.get("custentity_free_ns1_drawing_entry") is not None else None,
            )
            s.add(mkt_obj)

            acc_obj = CoreCustomerPortalAccess(
                customer_id=cid,
                give_access=parse_ns_bool(raw.get("giveaccess")) if raw.get("giveaccess") is not None else None,
                olv_cscorepak_access_date=_to_date(raw.get("custentity_olv_cscorepak_access_date")),
                olv_vmcorepak_access_date=_to_date(raw.get("custentity_olv_vmcorepak_access_date")),
                olv_notes=raw.get("custentity_olvnotes"),
                visits=raw.get("visits"),
                first_visit=parse_ns_datetime(raw.get("firstvisit")),
                last_visit=parse_ns_datetime(raw.get("lastvisit")),
                last_page_visited=raw.get("lastpagevisited"),
                referrer=raw.get("referrer"),
                clickstream=raw.get("clickstream"),
                web_lead=str(raw["weblead"]) if raw.get("weblead") is not None else None,
                assigned_website_id=raw.get("assignedwebsite"),
                source_website_id=raw.get("sourcewebsite"),
            )
            s.add(acc_obj)

            cust_fld_obj = CoreCustomerCustomField(
                customer_id=cid,
                custentity1=parse_ns_bool(raw.get("custentity1")) if raw.get("custentity1") is not None else None,
                demo_type_id=raw.get("custentity_demo_type"),
                lanyard_pin=raw.get("custentity_lanyard_pin"),
                olv_notes=raw.get("custentity_olvnotes"),
                olv_cscorepak_access_date=_to_date(raw.get("custentity_olv_cscorepak_access_date")),
                olv_vmcorepak_access_date=_to_date(raw.get("custentity_olv_vmcorepak_access_date")),
                me_sc_surcharge_exempted=parse_ns_bool(raw.get("custentity_me_sc_surcharge_exempted")) if raw.get("custentity_me_sc_surcharge_exempted") is not None else None,
                epp_rep=raw.get("custentity_epp_rep"),
                local_no_per_diem=raw.get("custentity_local_no_per_diem"),
                free_ns1_drawing_entry=parse_ns_bool(raw.get("custentity_free_ns1_drawing_entry")) if raw.get("custentity_free_ns1_drawing_entry") is not None else None,
                free_vm1_drawing_entry=parse_ns_bool(raw.get("custentity_free_vm1_drawing_entry")) if raw.get("custentity_free_vm1_drawing_entry") is not None else None,
                csm_2009_drawing=parse_ns_bool(raw.get("custentitycsm_2009_drawing")) if raw.get("custentitycsm_2009_drawing") is not None else None,
                fortis_contact_id=str(raw["custentity_fp_sp_contact_id"]) if raw.get("custentity_fp_sp_contact_id") is not None else None,
            )
            s.add(cust_fld_obj)

            affil_obj = CoreCustomerAffiliation(
                customer_id=cid,
                satellite=raw.get("custentity_satellite"),
                satellite_affiliation=raw.get("custentity_satellite_affiliation"),
                affiliate_mgd_countries=raw.get("custentity_affiliate_mgd_countries"),
                association_member=raw.get("custentity_association_member"),
                iahp_membership_start_date=_to_date(raw.get("custentity_iahp_membership_start_date")),
                anniversary_bi=_to_date(raw.get("custentity_anniversary_bi")),
                anniversary_uii=_to_date(raw.get("custentity_anniversary_uii")),
                promotional_sponsor=raw.get("custentity_promotional_sponsor"),
            )
            s.add(affil_obj)

            trans_obj = CoreCustomerTranslation(
                customer_id=cid,
                spoken_languages=raw.get("custentity_spoken_languages"),
                written_languages=raw.get("custentity_written_languages"),
            )
            s.add(trans_obj)

            qual_obj = CoreCustomerQualification(
                customer_id=cid,
                apprentice_applicant=raw.get("custentity_apprentice_applicant"),
                apprentice_approved=raw.get("custentity_apprentice_approved"),
                additional_certifications=raw.get("custentity_additional_certifications"),
                course_available_raw=raw.get("custentity_course_available"),
                course_prospect_raw=raw.get("custentity_course_prospect"),
                estimated_budget=parse_decimal(raw.get("estimatedbudget")) if raw.get("estimatedbudget") is not None else None,
                is_budget_approved=parse_ns_bool(raw.get("isbudgetapproved")) if raw.get("isbudgetapproved") is not None else None,
                sales_readiness_id=raw.get("salesreadiness"),
                buying_reason_id=raw.get("buyingreason"),
                buying_timeframe_id=raw.get("buyingtimeframe"),
            )
            s.add(qual_obj)

            cert_ck_obj = CoreCustomerCertCklist(
                customer_id=cid,
                has_customer_certifications=cert_cnt > 0,
                has_checklist_records=False,
                additional_certifications=raw.get("custentity_additional_certifications"),
                certifications_count=cert_cnt,
            )
            s.add(cert_ck_obj)
            s.flush()

            cust.sales_id = sales_obj.id
            cust.general_id = gen_obj.id
            cust.info_id = info_obj.id
            cust.financial_id = fin_obj.id
            cust.staff_qual_id = staff_obj.id
            cust.marketing_id = mkt_obj.id
            cust.access_id = acc_obj.id
            cust.custom_id = cust_fld_obj.id
            cust.affiliation_id = affil_obj.id
            cust.translation_id = trans_obj.id
            cust.qualification_id = qual_obj.id
            cust.cert_cklist_id = cert_ck_obj.id

            pei_active = pei_voided = 0
            for p in pei_rows:
                inact = parse_ns_bool(p.get("isinactive"), False)
                tgt_s, tgt_cid = (vs, vcid) if inact else (s, cid)
                if inact:
                    pei_voided += 1
                else:
                    pei_active += 1
                tgt_s.add(CoreCustomerPei(
                    customer_id=tgt_cid, netsuite_pei_id=str(p["id"]), name=p.get("name"),
                    message=p.get("custrecord_message"),
                    is_blocking=parse_ns_bool(p.get("custrecord_blocking_message"), False),
                    curriculum_id=p.get("custrecord_curriculum"), seminar_id=p.get("custrecord_seminar"),
                    seminar_name=p.get("seminar_name"),
                    owner_id=p.get("owner"),
                    owner_name=p.get("owner_name"),
                    date_last_class=_to_date(p.get("custrecord_pei_date_last_class")),
                    is_inactive=inact,
                ))

            cust_prof_cat_raw = raw.get("custentity_professional_category")
            cust_prof_cat_label = prof_cats.get(int(cust_prof_cat_raw)) if cust_prof_cat_raw is not None and str(cust_prof_cat_raw).isdigit() else cust_prof_cat_raw
            lic_active = lic_voided = 0
            for l in lic_rows:
                inact = parse_ns_bool(l.get("isinactive"), False)
                tgt_s, tgt_cid = (vs, vcid) if inact else (s, cid)
                if inact:
                    lic_voided += 1
                else:
                    lic_active += 1
                l_cat_id = l.get("custrecord_gs_professional_category")
                l_cat_name = prof_cats.get(int(l_cat_id)) if l_cat_id is not None else None
                tgt_s.add(CoreCustomerLicense(
                    customer_id=tgt_cid, netsuite_license_id=str(l["id"]),
                    license_number=l.get("custrecord_gs_license_number"),
                    state_id=l.get("custrecord_gs_state"),
                    state_code=l.get("state_code"),
                    state_name=l.get("state_name"),
                    customer_state=cust_state,
                    expire_date=_to_date(l.get("custrecord_gs_expire_date")),
                    prof_category_id=l_cat_id,
                    prof_category_name=l_cat_name,
                    professional_category=str(cust_prof_cat_label) if cust_prof_cat_label is not None else None,
                    professional_specialty=str(raw["custentity_professional_specialty"]) if raw.get("custentity_professional_specialty") is not None else None,
                    professional_title_email_display=raw.get("custentity_professional_title"),
                    is_inactive=inact,
                ))

            for m in mtg_rows:
                inact = parse_ns_bool(m.get("isinactive"), False)
                tgt_s, tgt_cid = (vs, vcid) if inact else (s, cid)
                tgt_s.add(CoreCustomerMeetingSite(
                    customer_id=tgt_cid, netsuite_mtg_site_id=str(m["id"]), name=m.get("name"),
                    meeting_site=m.get("custrecord_meeting_site"),
                    av_details=m.get("custrecord_av_mtg_site_details"),
                    catering_availability=m.get("custrecord_catering_availability"),
                    display_area=m.get("custrecord_display_area"),
                    display_table_avail=m.get("custrecord_display_table_avail"),
                    mtg_site_rates=m.get("custrecord_mtg_site_rates"),
                    parking=m.get("custrecord_parking"),
                    room_sizes=m.get("custrecord_room_sizes_mtg_site_details"),
                    scheduling_criteria=m.get("custrecord_scheduling_criteria_mtgsite"),
                    tx_table_avail=m.get("custrecord_tx_table_avail_mtg_site"),
                    is_inactive=parse_ns_bool(m.get("isinactive"), False),
                ))

            for idx, sr in enumerate(sys_rows, 1):
                s.add(CoreCustomerWorkflow(
                    customer_id=cid, netsuite_note_id=f"{sr.get('recordid')}_{idx}",
                    source_type="SystemNote", field_name=str(sr.get("field")) if sr.get("field") is not None else None,
                    old_value=str(sr.get("oldvalue")) if sr.get("oldvalue") is not None else None,
                    new_value=str(sr.get("newvalue")) if sr.get("newvalue") is not None else None,
                    context=str(sr.get("context")) if sr.get("context") is not None else None,
                    event_date=parse_ns_datetime(sr.get("date")),
                    sales_rep_id=raw.get("salesrep"),
                    workflow_history_count=len(sys_rows),
                ))

            for b in bank_rows:
                acct_raw = str(b.get("custrecord_2663_entity_acct_no") or "")
                masked = ("*" * max(0, len(acct_raw) - 4) + acct_raw[-4:]) if acct_raw else None
                btype = str(b.get("custrecord_2663_entity_bank_type") or "")
                if "refund" in btype.lower() or "credit" in btype.lower():
                    s.add(CoreCustomerBankCredit(
                        customer_id=cid, netsuite_bank_id=str(b["id"]),
                        customer_refund_enabled=parse_ns_bool(raw.get("custentity_2663_customer_refund")),
                        email_address_notif=raw.get("custentity_2663_email_address_notif"),
                        bank_name=b.get("custrecord_2663_entity_bank_name"),
                        acct_name=b.get("custrecord_2663_entity_acct_name"),
                        acct_no_masked=masked,
                        bank_code=b.get("custrecord_2663_entity_bank_code"),
                        branch_name=b.get("custrecord_2663_entity_branch_name"),
                        bic=b.get("custrecord_2663_entity_bic"),
                        country=str(b.get("custrecord_2663_entity_country")) if b.get("custrecord_2663_entity_country") is not None else None,
                        custref_file_format_id=raw.get("custentity_9572_custref_file_format"),
                    ))
                else:
                    s.add(CoreCustomerBankDebit(
                        customer_id=cid, netsuite_bank_id=str(b["id"]),
                        direct_debit_enabled=parse_ns_bool(raw.get("custentity_2663_direct_debit")),
                        bank_name=b.get("custrecord_2663_entity_bank_name"),
                        acct_name=b.get("custrecord_2663_entity_acct_name"),
                        acct_no_masked=masked,
                        bank_code=b.get("custrecord_2663_entity_bank_code"),
                        branch_name=b.get("custrecord_2663_entity_branch_name"),
                        bic=b.get("custrecord_2663_entity_bic"),
                        country=str(b.get("custrecord_2663_entity_country")) if b.get("custrecord_2663_entity_country") is not None else None,
                        dd_file_format_id=raw.get("custentity_9572_dd_file_format"),
                    ))

    print(
        f"Level 2 Loaded NS ID {cid_ns}: pei={pei_active} (voided={pei_voided}), "
        f"lic={lic_active} (voided={lic_voided}), mtg={len(mtg_rows)}, wf={len(sys_rows)}, bank={len(bank_rows)}"
    )


if __name__ == "__main__":
    main()
