"""
Load all Level 3 Sub-Section tables (linked via FK -> Level 2 Related List tables)
from live NetSuite ODBC for 1 Customer (default: NS ID 167).
"""
import argparse

from sqlalchemy import delete, select

from app.config.settings import get_settings
from app.connectors.netsuite.odbc_client import NetSuiteODBCClient
from app.connectors.postgres.session import get_session_factory, get_voided_session_factory
from app.transformation.customer_transformer import parse_decimal, parse_ns_bool, parse_ns_datetime
from database.schemas.models import (
    CoreCustomer,
    CoreCustomerAffiliation,
    CoreCustomerAffiliationContract,
    CoreCustomerBulkMerge,
    CoreCustomerCampaign,
    CoreCustomerCall,
    CoreCustomerCertChecklist,
    CoreCustomerCertification,
    CoreCustomerCertCklist,
    CoreCustomerClass,
    CoreCustomerCourseAvailable,
    CoreCustomerCourseProspect,
    CoreCustomerDateConflict,
    CoreCustomerEvent,
    CoreCustomerFinancial,
    CoreCustomerFinancialBalance,
    CoreCustomerFinancialTaxPricing,
    CoreCustomerGeneral,
    CoreCustomerGroupPricing,
    CoreCustomerInfo,
    CoreCustomerItemOrder,
    CoreCustomerItemPricing,
    CoreCustomerMarketing,
    CoreCustomerMarketingPreference,
    CoreCustomerMessage,
    CoreCustomerNote,
    CoreCustomerOpportunity,
    CoreCustomerPaymentInstrument,
    CoreCustomerQualification,
    CoreCustomerRoleMapping,
    CoreCustomerSales,
    CoreCustomerSalesItem,
    CoreCustomerStaffActivity,
    CoreCustomerStaffCertDate,
    CoreCustomerStaffQualification,
    CoreCustomerStaffTeaching,
    CoreCustomerStudyGroupInfo,
    CoreCustomerSubcustomer,
    CoreCustomerSubscription,
    CoreCustomerSystemNote,
    CoreCustomerTask,
    CoreCustomerTeacherFinance,
    CoreCustomerTransaction,
    CoreCustomerTransactionLine,
    CoreCustomerTranslation,
    CoreCustomerTranslationItem,
    CoreCustomerUpsell,
    CoreCustomerVoucher,
)

L3_CUSTOMER_COLS = (
    "id, balancesearch, overduebalancesearch, depositbalancesearch, unbilledorderssearch, "
    "daysoverduesearch, creditlimit, creditholdoverride, oncredithold, terms, pricelevel, "
    "taxable, taxexempt, taxitem, resalenumber, vatregnumber, "
    "custentity_teacher_finance_req, custentity_teacher_pay_notes, custentity_teacher_vase_stones_notes, "
    "custentity_levels_taught, custentity_old_bi_classes_taught, custentity_old_ui_classes_taught, "
    "custentity_year_first_taught, custentity_can_teach_30, "
    "custentity_nm_cert_start, custentity_nm_cert_expire, "
    "custentity_vm_practitioner_cert_start, custentity_vm_practitioner_cert_expire, "
    "custentity_vm_technique_cert_tart, custentity_vm_technique_cert_expire, "
    "custentity_cs_technique_cert_start, custentity_cs_technique_expiration, "
    "custentity_cs_diplomate_cert_start, custentity_cs_diplomate_cert_expiration, "
    "custentity_ldt_technique_cert_start, custentity_ldt_technique_cert_expire, "
    "custentity_pa_cert_start, custentity_pa_cert_expire, "
    "custentity_zb_certificate_start, custentity_zb_certificate_expire, "
    "custentity_unsubscribed_email, custentity_bad_email_address, custentity_no_postal_promotions, "
    "custentity_bi_opt_out_upledger_only, custentity_ui_opt_out_barral_only, "
    "custentity_holiday_card, custentity_name_source, "
    "custentity_contract_start_date_affiliate, custentity_contract_end_date_affiliate, "
    "custentity_contr_start_date_bi_sat, custentity_contr_end_bi_sat, "
    "custentity_contract_start_date_bi_spon, custentity_contract_end_date_bi_spon"
)

CERT_PROGRAMS = (
    ("NM", "custentity_nm_cert_start", "custentity_nm_cert_expire"),
    ("VM_PRACTITIONER", "custentity_vm_practitioner_cert_start", "custentity_vm_practitioner_cert_expire"),
    ("VM_TECHNIQUE", "custentity_vm_technique_cert_tart", "custentity_vm_technique_cert_expire"),
    ("CS_TECHNIQUE", "custentity_cs_technique_cert_start", "custentity_cs_technique_expiration"),
    ("CS_DIPLOMATE", "custentity_cs_diplomate_cert_start", "custentity_cs_diplomate_cert_expiration"),
    ("LDT_TECHNIQUE", "custentity_ldt_technique_cert_start", "custentity_ldt_technique_cert_expire"),
    ("PA", "custentity_pa_cert_start", "custentity_pa_cert_expire"),
    ("ZB", "custentity_zb_certificate_start", "custentity_zb_certificate_expire"),
)

CONTRACTS = (
    ("AFFILIATE", "custentity_contract_start_date_affiliate", "custentity_contract_end_date_affiliate"),
    ("BI_SATELLITE", "custentity_contr_start_date_bi_sat", "custentity_contr_end_bi_sat"),
    ("BI_SPONSOR", "custentity_contract_start_date_bi_spon", "custentity_contract_end_date_bi_spon"),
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


def _safe(ns: NetSuiteODBCClient, sql: str):
    try:
        return ns.execute_query(sql)
    except Exception:
        return []


def _to_date(val):
    dt = parse_ns_datetime(val)
    return dt.date() if dt else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Load Level 3 Section Tables for 1 NetSuite customer")
    parser.add_argument("--customer-id", type=int, default=167)
    args = parser.parse_args()
    cid_ns = int(args.customer_id)

    settings = get_settings()
    SessionLocal = get_session_factory()
    VoidedSessionLocal = get_voided_session_factory()

    with NetSuiteODBCClient(settings=settings) as ns:
        rows = ns.execute_query(f"SELECT {L3_CUSTOMER_COLS} FROM customer WHERE id = {cid_ns}")
        if not rows:
            print(f"Customer {cid_ns} not found.")
            return
        raw = dict(rows[0])

        tx_rows = _safe(
            ns,
            f"""
            SELECT id, tranid, trandate, type, foreigntotal, status, voided, memo
            FROM transaction
            WHERE entity = {cid_ns}
               OR id IN (SELECT DISTINCT transaction FROM transactionLine WHERE entity = {cid_ns})
            ORDER BY trandate DESC
            """,
        )
        note_rows = _safe(ns, f"SELECT id, title, note, notedate, notetype, direction, author FROM CustomerNote WHERE entity = {cid_ns}")
        msg_rows = _safe(
            ns,
            f"""
            SELECT id, subject, authoremail, recipientemail, messagedate, incoming, messagetype, hasattachment
            FROM Message WHERE entity = {cid_ns} OR recipient = {cid_ns}
            UNION
            SELECT m.id, m.subject, m.authoremail, m.recipientemail, m.messagedate, m.incoming, m.messagetype, m.hasattachment
            FROM Message m
            JOIN transaction t ON m.transaction = t.id
            WHERE t.entity = {cid_ns}
            """,
        )
        tx_line_rows = _safe(
            ns,
            f"""
            SELECT tl.transaction, tl.id AS line_id, tl.item, i.fullname AS item_name,
                   tl.quantity, tl.rate, tl.netamount, tl.accountinglinetype, tl.mainline, tl.taxline
            FROM transactionLine tl
            JOIN transaction t ON tl.transaction = t.id
            LEFT JOIN item i ON tl.item = i.id
            WHERE t.entity = {cid_ns}
               OR t.id IN (SELECT DISTINCT transaction FROM transactionLine WHERE entity = {cid_ns})
            """,
        )
        voucher_rows = _safe(
            ns,
            f"""
            SELECT t.id AS tran_id, t.tranid, t.trandate, t.voided, t.status,
                   tl.id AS line_id, tl.item, i.fullname AS item_name, tl.netamount
            FROM transactionLine tl
            JOIN transaction t ON t.id = tl.transaction
            JOIN item i ON i.id = tl.item
            WHERE (t.entity = {cid_ns} OR t.id IN (SELECT DISTINCT transaction FROM transactionLine WHERE entity = {cid_ns}))
              AND i.itemtype = 'GiftCert'
            """,
        )
        upsell_rows = _safe(
            ns,
            f"""
            SELECT u.item, i.fullname AS item_name, u.corrrelationfld, u.countfld
            FROM UpsellItem u
            LEFT JOIN item i ON i.id = u.item
            WHERE u.customer = {cid_ns}
            """,
        )
        event_rows = _safe(
            ns,
            f"""
            SELECT DISTINCT ce.id, ce.title, ce.startdate, ce.enddate, ce.status
            FROM CalendarEvent ce
            LEFT JOIN Attendee a ON a.calendarevent = ce.id
            WHERE ce.company = {cid_ns} OR a.attendee = {cid_ns}
            """,
        )
        opp_rows = _safe(ns, f"SELECT id, title, status, projectedtotal, probability, expectedclosedate FROM opportunity WHERE companyid = {cid_ns}")
        task_rows = _safe(
            ns,
            f"""
            SELECT DISTINCT t.id, t.title, t.status, t.duedate, t.completeddate
            FROM Task t
            LEFT JOIN TaskCompanyMap m ON m.task = t.id
            WHERE t.company = {cid_ns} OR m.company = {cid_ns}
            """,
        )
        call_rows = _safe(ns, f"SELECT id, title, status, startdate, completeddate FROM PhoneCall WHERE company = {cid_ns}")
        class_rows = _safe(
            ns,
            f"""
            SELECT t.id AS tran_id, t.tranid, t.trandate, t.status AS tran_status,
                   tl.item, i.fullname AS item_name, i.custitem_start_date AS start_date,
                   i.custitem_end_date AS end_date, i.custitem_itemclasscode AS class_code,
                   i.custitem_itemclasscity AS city, i.custitem_itemclassstate AS state
            FROM transaction t
            JOIN transactionline tl ON t.id = tl.transaction
            JOIN item i ON tl.item = i.id
            WHERE t.entity = {cid_ns}
              AND t.type IN ('CustInvc', 'CashSale')
              AND i.custitem_itemclasscode IS NOT NULL
              AND i.custitem_start_date IS NOT NULL
            ORDER BY t.trandate DESC
            """,
        )
        sub_rows = _safe(ns, f"SELECT subscription, subscribed, lastmodifieddate FROM CustomerSubscriptions WHERE entity = {cid_ns}")
        camp_rows = _safe(ns, f"SELECT campaign, campaignevent, title, response, datesent, responsedate FROM CustomerCampaigns WHERE entity = {cid_ns}")
        cert_rows = _safe(
            ns,
            f"""
            SELECT c.id, c.custrecord_certification AS cert_id, l.name AS cert_name,
                   c.custrecord_certified_date AS cert_date, c.isinactive
            FROM CUSTOMRECORD_CUSTOMER_CERTIFICATION c
            LEFT JOIN CUSTOMLIST_CERTIFICATION_LEVELS l ON c.custrecord_certification = l.id
            WHERE c.custrecord_certified_customer = {cid_ns}
            """,
        )
        chk_rows = _safe(
            ns,
            f"""
            SELECT id, name, custrecord_cstd_applicant_data_form, custrecord_cstd_case_studies,
                   custrecord_cstd_case_waiver, custrecord_cstd_objective_exam_results,
                   custrecord_cstd_prac_examiner, custrecord_cstt_app_data_form,
                   custrecord_cstt_objective_exam_results, custrecord_cstt_prac_exam_percentage,
                   custrecord_vmcert_applicant_data_form,
                   custrecord_cstt_essay_forwarded_to, custrecord_cstt_essay_results_stud_email,
                   custrecord_cstt_essay_results_date, custrecord_cstt_essay_results,
                   custrecord_cstd_essay_forwarded_to_date, custrecord_cstd_essay_forwarded_to,
                   isinactive
            FROM CUSTOMRECORD_CERTIFICATION_CHECKLIST
            WHERE custrecord_customer_cert_cklist_link = {cid_ns}
            """,
        )
        graders = {int(r["id"]): r["name"] for r in _safe(ns, "SELECT id, name FROM CUSTOMLIST_CST_ESSAY_GRADERS")}
        role_maps = []
        for mtype, tname in MAP_TABLES:
            for r in _safe(ns, f"SELECT mapone, maptwo FROM {tname} WHERE mapone = {cid_ns}"):
                if r.get("maptwo") is not None:
                    role_maps.append({"map_type": mtype, "target_id": str(r["maptwo"])})
        pay_inst_rows = _safe(
            ns,
            f"""
            SELECT id, instrumenttype, mask, isdefault, isinactive
            FROM paymentInstrument
            WHERE entity = {cid_ns}
            """,
        )
        sys_rows = _safe(ns, f"SELECT TOP 50 recordid, field, oldvalue, newvalue, context, date, name FROM SystemNote WHERE recordtypeid = -2 AND recordid = {cid_ns} ORDER BY date DESC")
        subcust_rows = _safe(ns, f"SELECT id, entityid, companyname, email, entitystatus FROM customer WHERE parent = {cid_ns}")
        course_avail_rows = _safe(ns, f"SELECT maptwo FROM MAP_customer_custentity_course_available WHERE mapone = {cid_ns}")
        course_prosp_rows = _safe(ns, f"SELECT maptwo FROM MAP_customer_custentity_course_prospect WHERE mapone = {cid_ns}")
        grp_price_rows = _safe(ns, f"SELECT category, pricelevel FROM CustomerGroupPricing WHERE entity = {cid_ns}")
        item_price_rows = _safe(ns, f"SELECT item, level, currency, price FROM customerItemPricing WHERE entity = {cid_ns}")
        date_conf_rows = _safe(ns, f"SELECT id, name, isinactive FROM CUSTOMRECORD_DATE_CONFLICT WHERE custrecord_dc_customer = {cid_ns}")
        sg_rows = _safe(ns, f"SELECT id, name, custrecord_curriculum_sg, custrecord_practice_group_sg, custrecord_city_sg, custrecord_state_sg, custrecord_country_sg, custrecord_virtual_sg, isinactive FROM CUSTOMRECORD_STUDY_GROUP_INFO WHERE custrecord_customer_sg = {cid_ns}")
        curricula = {int(r["id"]): r["name"] for r in _safe(ns, "SELECT id, name FROM CUSTOMLIST10")}
        item_orders_rows = _safe(ns, f"SELECT SUM(-tl.netamount) AS amt FROM transactionLine tl JOIN transaction t ON tl.transaction = t.id WHERE t.entity = {cid_ns} AND t.type IN ('CustInvc', 'CashSale') AND tl.mainline = 'F' AND tl.taxline = 'F' AND tl.item IS NOT NULL")

    with SessionLocal() as s, VoidedSessionLocal() as vs:
        with s.begin(), vs.begin():
            cust = s.execute(select(CoreCustomer).where(CoreCustomer.netsuite_id == str(cid_ns))).scalar_one()
            cid = cust.id
            sales = s.execute(select(CoreCustomerSales).where(CoreCustomerSales.customer_id == cid)).scalar_one()
            gen = s.execute(select(CoreCustomerGeneral).where(CoreCustomerGeneral.customer_id == cid)).scalar_one()
            info = s.execute(select(CoreCustomerInfo).where(CoreCustomerInfo.customer_id == cid)).scalar_one()
            fin = s.execute(select(CoreCustomerFinancial).where(CoreCustomerFinancial.customer_id == cid)).scalar_one()
            staff = s.execute(select(CoreCustomerStaffQualification).where(CoreCustomerStaffQualification.customer_id == cid)).scalar_one()
            qual = s.execute(select(CoreCustomerQualification).where(CoreCustomerQualification.customer_id == cid)).scalar_one()
            mkt = s.execute(select(CoreCustomerMarketing).where(CoreCustomerMarketing.customer_id == cid)).scalar_one()
            affil = s.execute(select(CoreCustomerAffiliation).where(CoreCustomerAffiliation.customer_id == cid)).scalar_one()
            cert_ck = s.execute(select(CoreCustomerCertCklist).where(CoreCustomerCertCklist.customer_id == cid)).scalar_one()
            trans = s.execute(select(CoreCustomerTranslation).where(CoreCustomerTranslation.customer_id == cid)).scalar_one()

            vcust = vs.execute(select(CoreCustomer).where(CoreCustomer.netsuite_id == str(cid_ns))).scalar_one()
            vcid = vcust.id
            vsales = vs.execute(select(CoreCustomerSales).where(CoreCustomerSales.customer_id == vcid)).scalar_one()
            vinfo = vs.execute(select(CoreCustomerInfo).where(CoreCustomerInfo.customer_id == vcid)).scalar_one()
            vfin = vs.execute(select(CoreCustomerFinancial).where(CoreCustomerFinancial.customer_id == vcid)).scalar_one()
            vstaff = vs.execute(select(CoreCustomerStaffQualification).where(CoreCustomerStaffQualification.customer_id == vcid)).scalar_one()
            vcert_ck = vs.execute(select(CoreCustomerCertCklist).where(CoreCustomerCertCklist.customer_id == vcid)).scalar_one()

            vs.execute(delete(CoreCustomerTransaction).where(CoreCustomerTransaction.sales_id == vsales.id))
            vs.execute(delete(CoreCustomerVoucher).where(CoreCustomerVoucher.sales_id == vsales.id))
            vs.execute(delete(CoreCustomerDateConflict).where(CoreCustomerDateConflict.sales_id == vsales.id))
            vs.execute(delete(CoreCustomerClass).where(CoreCustomerClass.info_id == vinfo.id))
            vs.execute(delete(CoreCustomerPaymentInstrument).where(CoreCustomerPaymentInstrument.financial_id == vfin.id))
            vs.execute(delete(CoreCustomerStudyGroupInfo).where(CoreCustomerStudyGroupInfo.staff_qual_id == vstaff.id))
            vs.execute(delete(CoreCustomerCertification).where(CoreCustomerCertification.cert_cklist_id == vcert_ck.id))
            vs.execute(delete(CoreCustomerCertChecklist).where(CoreCustomerCertChecklist.cert_cklist_id == vcert_ck.id))
            vs.flush()

            # Clear previous Level 3 rows for these parents
            s.execute(delete(CoreCustomerNote).where(CoreCustomerNote.sales_id == sales.id))
            s.execute(delete(CoreCustomerMessage).where(CoreCustomerMessage.sales_id == sales.id))
            s.execute(delete(CoreCustomerSalesItem).where(CoreCustomerSalesItem.sales_id == sales.id))
            s.execute(delete(CoreCustomerVoucher).where(CoreCustomerVoucher.sales_id == sales.id))
            s.execute(delete(CoreCustomerUpsell).where(CoreCustomerUpsell.sales_id == sales.id))
            s.execute(delete(CoreCustomerEvent).where(CoreCustomerEvent.sales_id == sales.id))
            s.execute(delete(CoreCustomerOpportunity).where(CoreCustomerOpportunity.sales_id == sales.id))
            s.execute(delete(CoreCustomerTask).where(CoreCustomerTask.sales_id == sales.id))
            s.execute(delete(CoreCustomerCall).where(CoreCustomerCall.sales_id == sales.id))
            s.execute(delete(CoreCustomerDateConflict).where(CoreCustomerDateConflict.sales_id == sales.id))
            s.execute(delete(CoreCustomerTransaction).where(CoreCustomerTransaction.sales_id == sales.id))
            s.execute(delete(CoreCustomerSystemNote).where(CoreCustomerSystemNote.general_id == gen.id))
            s.execute(delete(CoreCustomerSubcustomer).where(CoreCustomerSubcustomer.general_id == gen.id))
            s.execute(delete(CoreCustomerClass).where(CoreCustomerClass.info_id == info.id))
            s.execute(delete(CoreCustomerCourseAvailable).where(CoreCustomerCourseAvailable.info_id == info.id))
            s.execute(delete(CoreCustomerCourseProspect).where(CoreCustomerCourseProspect.info_id == info.id))
            s.execute(delete(CoreCustomerGroupPricing).where(CoreCustomerGroupPricing.financial_id == fin.id))
            s.execute(delete(CoreCustomerItemPricing).where(CoreCustomerItemPricing.financial_id == fin.id))
            s.execute(delete(CoreCustomerItemOrder).where(CoreCustomerItemOrder.marketing_id == mkt.id))
            s.execute(delete(CoreCustomerFinancialBalance).where(CoreCustomerFinancialBalance.financial_id == fin.id))
            s.execute(delete(CoreCustomerFinancialTaxPricing).where(CoreCustomerFinancialTaxPricing.financial_id == fin.id))
            s.execute(delete(CoreCustomerTeacherFinance).where(CoreCustomerTeacherFinance.financial_id == fin.id))
            s.execute(delete(CoreCustomerPaymentInstrument).where(CoreCustomerPaymentInstrument.financial_id == fin.id))
            s.execute(delete(CoreCustomerStaffTeaching).where(CoreCustomerStaffTeaching.staff_qual_id == staff.id))
            s.execute(delete(CoreCustomerStaffCertDate).where(CoreCustomerStaffCertDate.staff_qual_id == staff.id))
            s.execute(delete(CoreCustomerStaffActivity).where(CoreCustomerStaffActivity.staff_qual_id == staff.id))
            s.execute(delete(CoreCustomerStudyGroupInfo).where(CoreCustomerStudyGroupInfo.staff_qual_id == staff.id))
            s.execute(delete(CoreCustomerRoleMapping).where(CoreCustomerRoleMapping.qualification_id == qual.id))
            s.execute(delete(CoreCustomerMarketingPreference).where(CoreCustomerMarketingPreference.marketing_id == mkt.id))
            s.execute(delete(CoreCustomerSubscription).where(CoreCustomerSubscription.marketing_id == mkt.id))
            s.execute(delete(CoreCustomerCampaign).where(CoreCustomerCampaign.marketing_id == mkt.id))
            s.execute(delete(CoreCustomerAffiliationContract).where(CoreCustomerAffiliationContract.affiliation_id == affil.id))
            s.execute(delete(CoreCustomerCertification).where(CoreCustomerCertification.cert_cklist_id == cert_ck.id))
            s.execute(delete(CoreCustomerCertChecklist).where(CoreCustomerCertChecklist.cert_cklist_id == cert_ck.id))
            s.execute(delete(CoreCustomerTranslationItem).where(CoreCustomerTranslationItem.translation_id == trans.id))
            s.flush()

            # 1. Sales -> Notes + Messages + Transactions + Lines + Classes
            for n in note_rows:
                s.add(CoreCustomerNote(
                    sales_id=sales.id, netsuite_note_id=str(n["id"]),
                    title=n.get("title"), note_text=n.get("note"),
                    note_date=str(n.get("notedate")) if n.get("notedate") else None,
                    note_type_id=n.get("notetype"), direction_id=n.get("direction"), author_id=n.get("author"),
                ))

            for m in msg_rows:
                s.add(CoreCustomerMessage(
                    sales_id=sales.id, netsuite_message_id=str(m["id"]),
                    subject=m.get("subject"), author_email=m.get("authoremail"),
                    recipient_email=m.get("recipientemail"),
                    message_date=str(m.get("messagedate")) if m.get("messagedate") else None,
                    incoming=str(m.get("incoming")) if m.get("incoming") is not None else None,
                    message_type_id=str(m.get("messagetype")) if m.get("messagetype") is not None else None,
                    has_attachment=parse_ns_bool(m.get("hasattachment")) if m.get("hasattachment") is not None else None,
                ))

            tx_uuid_map = {}
            tx_db_map = {}
            tx_valid_cnt = tx_voided_cnt = 0
            for tx in tx_rows:
                is_void = (tx.get("voided") == "T" or tx.get("status") == "V")
                tgt_s, tgt_sales_id = (vs, vsales.id) if is_void else (s, sales.id)
                if is_void:
                    tx_voided_cnt += 1
                else:
                    tx_valid_cnt += 1
                tx_obj = CoreCustomerTransaction(
                    sales_id=tgt_sales_id,
                    netsuite_transaction_id=str(tx["id"]),
                    tran_id_display=tx.get("tranid"),
                    tran_date=str(tx.get("trandate"))[:10] if tx.get("trandate") else None,
                    tran_type=tx.get("type"),
                    foreign_total=parse_decimal(tx.get("foreigntotal")),
                    status=tx.get("status"),
                    memo=tx.get("memo"),
                    is_vendor_tx=(tx.get("type") in ("VendBill", "VendPymt")),
                )
                tgt_s.add(tx_obj)
                tx_uuid_map[str(tx["id"])] = tx_obj
                tx_db_map[str(tx["id"])] = tgt_s
            s.flush()
            vs.flush()

            seen_lines = set()
            for ln in tx_line_rows:
                tx_obj = tx_uuid_map.get(str(ln["transaction"]))
                tgt_s = tx_db_map.get(str(ln["transaction"]))
                lid = str(ln["line_id"])
                if tx_obj is None or tgt_s is None or (tx_obj.id, lid) in seen_lines:
                    continue
                seen_lines.add((tx_obj.id, lid))
                tgt_s.add(CoreCustomerTransactionLine(
                    transaction_id=tx_obj.id,
                    line_id=lid,
                    item_id=str(ln["item"]) if ln.get("item") is not None else None,
                    item_name=ln.get("item_name"),
                    quantity=parse_decimal(ln.get("quantity")) if ln.get("quantity") is not None else None,
                    rate=parse_decimal(ln.get("rate")) if ln.get("rate") is not None else None,
                    net_amount=parse_decimal(ln.get("netamount")) if ln.get("netamount") is not None else None,
                    accounting_line_type=ln.get("accountinglinetype"),
                    is_mainline=parse_ns_bool(ln.get("mainline")) if ln.get("mainline") is not None else None,
                    is_taxline=parse_ns_bool(ln.get("taxline")) if ln.get("taxline") is not None else None,
                ))

            seen_cls = set()
            seen_vcls = set()
            for cl in class_rows:
                code = (cl.get("class_code") or "").strip()
                if not code:
                    continue
                is_void = (cl.get("tran_status") == "V")
                tgt_s, tgt_info_id, seen_set = (vs, vinfo.id, seen_vcls) if is_void else (s, info.id, seen_cls)
                if code in seen_set:
                    continue
                seen_set.add(code)
                tgt_s.add(CoreCustomerClass(
                    info_id=tgt_info_id,
                    netsuite_tran_id=str(cl["tran_id"]),
                    item_id=str(cl["item"]),
                    tran_id_display=cl.get("tranid"),
                    tran_date=str(cl.get("trandate"))[:10] if cl.get("trandate") else None,
                    class_code=code,
                    item_name=cl.get("item_name"),
                    start_date=str(cl.get("start_date"))[:10] if cl.get("start_date") else None,
                    end_date=str(cl.get("end_date"))[:10] if cl.get("end_date") else None,
                    city=str(cl.get("city")) if cl.get("city") is not None else None,
                    state=str(cl.get("state")) if cl.get("state") is not None else None,
                    is_future=False,
                ))

            # 2. Financial -> Balances, Tax/Pricing, Teacher Finance
            s.add(CoreCustomerFinancialBalance(
                financial_id=fin.id,
                balance_search=parse_decimal(raw.get("balancesearch")),
                overdue_balance_search=parse_decimal(raw.get("overduebalancesearch")),
                deposit_balance_search=parse_decimal(raw.get("depositbalancesearch")),
                unbilled_orders_search=parse_decimal(raw.get("unbilledorderssearch")),
                days_overdue=raw.get("daysoverduesearch"),
            ))
            s.add(CoreCustomerFinancialTaxPricing(
                financial_id=fin.id,
                credit_limit=parse_decimal(raw.get("creditlimit")) if raw.get("creditlimit") is not None else None,
                credit_hold_override=str(raw["creditholdoverride"]) if raw.get("creditholdoverride") else None,
                on_credit_hold=str(raw["oncredithold"]) if raw.get("oncredithold") else None,
                terms_id=raw.get("terms"),
                price_level_id=raw.get("pricelevel"),
                taxable=parse_ns_bool(raw.get("taxable")) if raw.get("taxable") is not None else None,
                tax_exempt=str(raw["taxexempt"]) if raw.get("taxexempt") else None,
                tax_item_id=raw.get("taxitem"),
                resale_number=raw.get("resalenumber"),
                vat_reg_number=raw.get("vatregnumber"),
            ))
            s.add(CoreCustomerTeacherFinance(
                financial_id=fin.id,
                teacher_finance_req=raw.get("custentity_teacher_finance_req"),
                teacher_pay_notes=raw.get("custentity_teacher_pay_notes"),
                teacher_vase_stones_notes=raw.get("custentity_teacher_vase_stones_notes"),
            ))
            for pi in pay_inst_rows:
                s.add(CoreCustomerPaymentInstrument(
                    financial_id=fin.id,
                    netsuite_instrument_id=str(pi["id"]),
                    instrument_type=str(pi.get("instrumenttype")) if pi.get("instrumenttype") is not None else None,
                    mask=pi.get("mask"),
                    is_default=parse_ns_bool(pi.get("isdefault"), False),
                    is_inactive=parse_ns_bool(pi.get("isinactive"), False),
                ))

            # 3. Staff Qual -> Teaching + Cert Dates
            s.add(CoreCustomerStaffTeaching(
                staff_qual_id=staff.id,
                levels_taught=raw.get("custentity_levels_taught"),
                old_bi_classes_taught=raw.get("custentity_old_bi_classes_taught"),
                old_ui_classes_taught=raw.get("custentity_old_ui_classes_taught"),
                year_first_taught=_to_date(raw.get("custentity_year_first_taught")),
                can_teach_30=parse_ns_bool(raw.get("custentity_can_teach_30")) if raw.get("custentity_can_teach_30") is not None else None,
            ))
            for prog, s_col, e_col in CERT_PROGRAMS:
                sd, ed = _to_date(raw.get(s_col)), _to_date(raw.get(e_col))
                if sd or ed:
                    s.add(CoreCustomerStaffCertDate(staff_qual_id=staff.id, cert_program=prog, start_date=sd, expire_date=ed))

            # 4. Qualification -> Role Mappings
            seen_rm = set()
            for rm in role_maps:
                k = (rm["map_type"], rm["target_id"])
                if k not in seen_rm:
                    seen_rm.add(k)
                    s.add(CoreCustomerRoleMapping(qualification_id=qual.id, map_type=rm["map_type"], target_id=rm["target_id"]))

            # 5. Marketing -> Preferences + Subscriptions + Campaigns
            s.add(CoreCustomerMarketingPreference(
                marketing_id=mkt.id,
                unsubscribed_email=parse_ns_bool(raw.get("custentity_unsubscribed_email")) if raw.get("custentity_unsubscribed_email") is not None else None,
                bad_email_address=parse_ns_bool(raw.get("custentity_bad_email_address")) if raw.get("custentity_bad_email_address") is not None else None,
                no_postal_promotions=parse_ns_bool(raw.get("custentity_no_postal_promotions")) if raw.get("custentity_no_postal_promotions") is not None else None,
                bi_opt_out_upledger_only=parse_ns_bool(raw.get("custentity_bi_opt_out_upledger_only")) if raw.get("custentity_bi_opt_out_upledger_only") is not None else None,
                ui_opt_out_barral_only=parse_ns_bool(raw.get("custentity_ui_opt_out_barral_only")) if raw.get("custentity_ui_opt_out_barral_only") is not None else None,
                holiday_card=str(raw["custentity_holiday_card"]) if raw.get("custentity_holiday_card") else None,
                name_source=raw.get("custentity_name_source"),
            ))
            for sub in sub_rows:
                s.add(CoreCustomerSubscription(
                    marketing_id=mkt.id,
                    subscription_id=int(sub["subscription"]),
                    subscribed=parse_ns_bool(sub.get("subscribed"), False),
                    last_modified_date=parse_ns_datetime(sub.get("lastmodifieddate")),
                ))
            seen_camp = set()
            for cp in camp_rows:
                ck = (str(cp.get("campaign") or ""), str(cp.get("campaignevent") or ""))
                if ck not in seen_camp:
                    seen_camp.add(ck)
                    s.add(CoreCustomerCampaign(
                        marketing_id=mkt.id,
                        campaign_id=ck[0],
                        campaign_event_id=ck[1],
                        title=cp.get("title"),
                        response=str(cp["response"]) if cp.get("response") is not None else None,
                        date_sent=parse_ns_datetime(cp.get("datesent")),
                        response_date=parse_ns_datetime(cp.get("responsedate")),
                    ))

            # 6. Affiliation -> Contracts
            for ctype, s_col, e_col in CONTRACTS:
                sd, ed = _to_date(raw.get(s_col)), _to_date(raw.get(e_col))
                if sd or ed:
                    s.add(CoreCustomerAffiliationContract(affiliation_id=affil.id, contract_type=ctype, start_date=sd, end_date=ed))

            # 7. Cert Cklist -> Certifications + Checklist
            for ct in cert_rows:
                s.add(CoreCustomerCertification(
                    cert_cklist_id=cert_ck.id,
                    netsuite_cert_record_id=str(ct["id"]),
                    cert_id=str(ct["cert_id"]) if ct.get("cert_id") is not None else None,
                    cert_name=ct.get("cert_name"),
                    cert_date=_to_date(ct.get("cert_date")),
                    is_inactive=parse_ns_bool(ct.get("isinactive"), False),
                ))
            for ch in chk_rows:
                s.add(CoreCustomerCertChecklist(
                    cert_cklist_id=cert_ck.id,
                    netsuite_checklist_id=str(ch["id"]),
                    name=ch.get("name"),
                    cstd_applicant_data_form=str(ch["custrecord_cstd_applicant_data_form"]) if ch.get("custrecord_cstd_applicant_data_form") is not None else None,
                    cstd_case_studies=str(ch["custrecord_cstd_case_studies"]) if ch.get("custrecord_cstd_case_studies") is not None else None,
                    cstd_case_waiver=str(ch["custrecord_cstd_case_waiver"]) if ch.get("custrecord_cstd_case_waiver") is not None else None,
                    cstd_objective_exam_results=str(ch["custrecord_cstd_objective_exam_results"]) if ch.get("custrecord_cstd_objective_exam_results") is not None else None,
                    cstd_prac_examiner=str(ch["custrecord_cstd_prac_examiner"]) if ch.get("custrecord_cstd_prac_examiner") is not None else None,
                    cstt_app_data_form=str(ch["custrecord_cstt_app_data_form"]) if ch.get("custrecord_cstt_app_data_form") is not None else None,
                    cstt_objective_exam_results=str(ch["custrecord_cstt_objective_exam_results"]) if ch.get("custrecord_cstt_objective_exam_results") is not None else None,
                    cstt_prac_exam_percentage=str(ch["custrecord_cstt_prac_exam_percentage"]) if ch.get("custrecord_cstt_prac_exam_percentage") is not None else None,
                    vmcert_applicant_data_form=str(ch["custrecord_vmcert_applicant_data_form"]) if ch.get("custrecord_vmcert_applicant_data_form") is not None else None,
                    cstt_essay_forwarded_to=graders.get(int(ch["custrecord_cstt_essay_forwarded_to"]), str(ch["custrecord_cstt_essay_forwarded_to"])) if ch.get("custrecord_cstt_essay_forwarded_to") is not None else None,
                    cstt_essay_results_student_email="Yes" if ch.get("custrecord_cstt_essay_results_stud_email") == "T" else ("No" if ch.get("custrecord_cstt_essay_results_stud_email") == "F" else None),
                    cstt_essay_results_date=_to_date(ch.get("custrecord_cstt_essay_results_date")),
                    cstt_essay_results=parse_decimal(ch.get("custrecord_cstt_essay_results")) if ch.get("custrecord_cstt_essay_results") is not None else None,
                    cstd_essay_forwarded_to_date=_to_date(ch.get("custrecord_cstd_essay_forwarded_to_date")),
                    cstd_essay_forwarded_to=graders.get(int(ch["custrecord_cstd_essay_forwarded_to"]), str(ch["custrecord_cstd_essay_forwarded_to"])) if ch.get("custrecord_cstd_essay_forwarded_to") is not None else None,
                    is_inactive=parse_ns_bool(ch.get("isinactive"), False),
                ))
            cert_ck.has_checklist_records = len(chk_rows) > 0
            cert_ck.certifications_count = len(cert_rows)
            cert_ck.checklist_count = len(chk_rows)

            # Sales Items & Marketing Item Orders aggregated from unvoided tx_line_rows
            item_agg = {}
            for ln in tx_line_rows:
                if tx_db_map.get(str(ln["transaction"])) is not s:
                    continue
                iid = str(ln["item"]) if ln.get("item") is not None else None
                if not iid:
                    continue
                qty = parse_decimal(ln.get("quantity")) or 0
                amt = parse_decimal(ln.get("netamount")) or 0
                cur = item_agg.setdefault(iid, {"name": ln.get("item_name"), "qty": 0, "amt": 0})
                cur["qty"] += qty
                cur["amt"] += amt
            for iid, agg in item_agg.items():
                s.add(CoreCustomerSalesItem(sales_id=sales.id, item_id=iid, item_name=agg["name"], quantity=agg["qty"], total_amount=agg["amt"]))
                s.add(CoreCustomerItemOrder(marketing_id=mkt.id, item_id=iid, item_name=agg["name"], quantity=agg["qty"], total_amount=agg["amt"]))

            voucher_valid_cnt = voucher_voided_cnt = 0
            seen_vouchers = set()
            for v in voucher_rows:
                vid = f"{v['tran_id']}_{v['line_id']}"
                if vid in seen_vouchers:
                    continue
                seen_vouchers.add(vid)
                is_void = (v.get("voided") == "T" or v.get("status") == "V")
                tgt_s, tgt_sales_id = (vs, vsales.id) if is_void else (s, sales.id)
                if is_void:
                    voucher_voided_cnt += 1
                else:
                    voucher_valid_cnt += 1
                tgt_s.add(CoreCustomerVoucher(
                    sales_id=tgt_sales_id,
                    netsuite_voucher_id=vid,
                    voucher_code=v.get("tranid"),
                    amount=parse_decimal(v.get("netamount")) if v.get("netamount") is not None else None,
                    issue_date=_to_date(v.get("trandate")),
                    status=v.get("item_name") or v.get("status"),
                ))

            upsell_agg = {}
            for u in upsell_rows:
                if u.get("item") is None:
                    continue
                uid = str(u["item"])
                cur = upsell_agg.setdefault(uid, {"name": u.get("item_name"), "corr": u.get("corrrelationfld"), "cnt": 0})
                if u.get("countfld") is not None:
                    cur["cnt"] += int(u["countfld"])
            for uid, uagg in upsell_agg.items():
                s.add(CoreCustomerUpsell(
                    sales_id=sales.id,
                    item_id=uid,
                    item_name=uagg["name"],
                    correlation=parse_decimal(uagg["corr"]) if uagg["corr"] is not None else None,
                    count=uagg["cnt"] or None,
                ))

            seen_ev = set()
            for ev in event_rows:
                eid = str(ev["id"])
                if eid in seen_ev:
                    continue
                seen_ev.add(eid)
                s.add(CoreCustomerEvent(
                    sales_id=sales.id,
                    netsuite_event_id=eid,
                    title=ev.get("title"),
                    start_date=parse_ns_datetime(ev.get("startdate")),
                    end_date=parse_ns_datetime(ev.get("enddate")),
                    status=str(ev.get("status")) if ev.get("status") is not None else None,
                ))

            for op in opp_rows:
                s.add(CoreCustomerOpportunity(
                    sales_id=sales.id,
                    netsuite_opportunity_id=str(op["id"]),
                    title=op.get("title"),
                    status=str(op.get("status")) if op.get("status") is not None else None,
                    projected_total=parse_decimal(op.get("projectedtotal")) if op.get("projectedtotal") is not None else None,
                    probability=parse_decimal(op.get("probability")) if op.get("probability") is not None else None,
                    expected_close_date=_to_date(op.get("expectedclosedate")),
                ))

            seen_tk = set()
            for tk in task_rows:
                tid = str(tk["id"])
                if tid in seen_tk:
                    continue
                seen_tk.add(tid)
                s.add(CoreCustomerTask(
                    sales_id=sales.id,
                    netsuite_task_id=tid,
                    title=tk.get("title"),
                    status=str(tk.get("status")) if tk.get("status") is not None else None,
                    due_date=_to_date(tk.get("duedate")),
                    completed_date=_to_date(tk.get("completeddate")),
                ))

            for cl_row in call_rows:
                s.add(CoreCustomerCall(
                    sales_id=sales.id,
                    netsuite_call_id=str(cl_row["id"]),
                    title=cl_row.get("title"),
                    status=str(cl_row.get("status")) if cl_row.get("status") is not None else None,
                    start_date=parse_ns_datetime(cl_row.get("startdate")),
                    completed_date=parse_ns_datetime(cl_row.get("completeddate")),
                ))

            for idx, sr in enumerate(sys_rows, 1):
                s.add(CoreCustomerSystemNote(
                    general_id=gen.id, netsuite_note_id=f"{sr.get('recordid')}_{idx}",
                    field_name=str(sr.get("field")) if sr.get("field") is not None else None,
                    old_value=str(sr.get("oldvalue")) if sr.get("oldvalue") is not None else None,
                    new_value=str(sr.get("newvalue")) if sr.get("newvalue") is not None else None,
                    context=str(sr.get("context")) if sr.get("context") is not None else None,
                    note_date=parse_ns_datetime(sr.get("date")),
                ))
            for sc in subcust_rows:
                s.add(CoreCustomerSubcustomer(
                    general_id=gen.id, netsuite_subcustomer_id=str(sc["id"]),
                    entity_id=sc.get("entityid"), company_name=sc.get("companyname"),
                    email=sc.get("email"), status=str(sc.get("entitystatus")) if sc.get("entitystatus") is not None else None,
                ))
            for ca in course_avail_rows:
                if ca.get("maptwo") is not None:
                    s.add(CoreCustomerCourseAvailable(info_id=info.id, course_id=str(ca["maptwo"])))
            for cp in course_prosp_rows:
                if cp.get("maptwo") is not None:
                    s.add(CoreCustomerCourseProspect(info_id=info.id, course_id=str(cp["maptwo"])))
            for gp in grp_price_rows:
                if gp.get("category") is not None:
                    s.add(CoreCustomerGroupPricing(financial_id=fin.id, group_id=str(gp["category"]), price_level_id=gp.get("pricelevel")))
            for ip in item_price_rows:
                if ip.get("item") is not None:
                    s.add(CoreCustomerItemPricing(financial_id=fin.id, item_id=str(ip["item"]), price_level_id=ip.get("level"), currency_id=ip.get("currency"), unit_price=parse_decimal(ip.get("price")) if ip.get("price") is not None else None))
            for dc in date_conf_rows:
                s.add(CoreCustomerDateConflict(sales_id=sales.id, netsuite_conflict_id=str(dc["id"]), name=dc.get("name"), is_inactive=parse_ns_bool(dc.get("isinactive"), False)))
            for sg in sg_rows:
                cid_sg = sg.get("custrecord_curriculum_sg")
                s.add(CoreCustomerStudyGroupInfo(
                    staff_qual_id=staff.id, netsuite_sg_id=str(sg["id"]), name=sg.get("name"),
                    curriculum_id=cid_sg, curriculum=curricula.get(int(cid_sg)) if cid_sg is not None else None,
                    practice_group=parse_ns_bool(sg.get("custrecord_practice_group_sg")) if sg.get("custrecord_practice_group_sg") is not None else None,
                    city=sg.get("custrecord_city_sg"), state_id=sg.get("custrecord_state_sg"),
                    country_id=sg.get("custrecord_country_sg"),
                    is_virtual=parse_ns_bool(sg.get("custrecord_virtual_sg")) if sg.get("custrecord_virtual_sg") is not None else None,
                    is_inactive=parse_ns_bool(sg.get("isinactive"), False),
                ))
            staff.study_group_info_count = len(sg_rows)

            sales.user_notes_count = len(note_rows)
            sales.items_count = len(item_agg)
            sales.events_count = len(seen_ev)
            sales.messages_count = len(msg_rows)
            sales.opportunities_count = len(opp_rows)
            sales.vouchers_count = voucher_valid_cnt
            sales.upsell_count = len(upsell_agg)
            sales.transactions_count = tx_valid_cnt
            sales.date_conflict_count = len(date_conf_rows)
            sales.tasks_count = len(seen_tk)
            sales.calls_count = len(call_rows)
            vsales.transactions_count = tx_voided_cnt
            vsales.vouchers_count = voucher_voided_cnt
            gen.system_notes_count = len(sys_rows)
            gen.subcustomers_count = len(subcust_rows)
            info.class_taken_count = len(seen_cls)
            info.course_available_count = len(course_avail_rows)
            info.course_prospect_count = len(course_prosp_rows)
            fin.payment_info_count = sum(1 for pi in pay_inst_rows if not parse_ns_bool(pi.get("isinactive"), False))
            fin.group_pricing_count = len(grp_price_rows)
            fin.item_pricing_count = len(item_price_rows)
            mkt.campaigns_count = len(seen_camp)
            mkt.item_orders_amount = parse_decimal(item_orders_rows[0]["amt"]) if item_orders_rows and item_orders_rows[0].get("amt") is not None else 0

    print(
        f"Level 3 Loaded NS ID {cid_ns}: notes={len(note_rows)}, msgs={len(msg_rows)}, "
        f"tx={tx_valid_cnt} (voided={tx_voided_cnt}), tx_lines={len(seen_lines)}, sales_items={len(item_agg)}, "
        f"classes={len(seen_cls)} (voided={len(seen_vcls)}), sys_notes={len(sys_rows)}, subs={len(sub_rows)}, "
        f"camps={len(seen_camp)}, role_maps={len(seen_rm)}, certs={len(cert_rows)}, checklists={len(chk_rows)}"
    )


if __name__ == "__main__":
    main()
