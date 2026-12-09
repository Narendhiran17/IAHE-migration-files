# 06 — Customer 360 Field Discovery & Normalized PostgreSQL Table Plan

> **Source Catalog:** Verified directly against live `NetSuite2.com` ODBC ([customer_odbc_raw_catalog.txt](file:///c:/Users/naren/Downloads/DATA_MIGRATION_SHARE/docs/customer_odbc_raw_catalog.txt) — **279** `customer` columns + **547** related tables).  
> **Goal:** Store each NetSuite Customer section in **separate normalized PostgreSQL tables** under `core.*` instead of a single `custom_attributes` JSONB blob.

---

## 1. Section-to-NetSuite Source & Proposed PostgreSQL Table Mapping

| # | NetSuite UI Section | NetSuite Source (`customer` columns / child tables) | Proposed PostgreSQL Table (`core.*`) |
|---|---|---|---|
| 1 | **Header / Primary Info / General / Info** | `customer` core identity, contact, status, demographics (`id`, `entityid`, `firstname`, `lastname`, `altname`, `companyname`, `email`, `phone`, `mobilephone`, `homephone`, `altphone`, `fax`, `url`, `custentity_website`, `custentity_nickname`, `custentity_professional_title`, `custentity_ui_id_number`, `custentity_gender`, `custentity_birth_date`, `custentity_preferred_pronoun`, `comments`, `isinactive`, `entitystatus`, `stage`) | `core.customers` *(existing, expanded)* |
| 2 | **Address** | `customerAddressbook` + `customerAddressbookEntityAddress` + `custentity_bad_address` | `core.customer_addresses` *(existing)* |
| 3 | **PEI** | `CUSTOMRECORD_PEI` (`id`, `name`, `custrecord_message`, `custrecord_blocking_message`) | `core.customer_pei` |
| 4 | **License Info** | `CUSTOMRECORD_GS_LICENSE_INFORMATION` + `state` + `custentity_license_notes` | `core.customer_licenses` |
| 5 | **Financial** | `customer` (`balancesearch`, `overduebalancesearch`, `depositbalancesearch`, `unbilledorderssearch`, `daysoverduesearch`, `creditlimit`, `creditholdoverride`, `oncredithold`, `terms`, `currency`, `taxable`, `taxexempt`, `taxitem`, `pricelevel`, `receivablesaccount`, `custentity_teacher_finance_req`, `custentity_teacher_pay_notes`) | `core.customer_financials` |
| 6 | **Sales & Transactions** | `transaction` + `transactionLine` (`CustInvc`, `SalesOrd`, `CashSale`, `CustPymt`, `CustCred`, `CustRfnd`, `ItemShip`, `Estimate`) | `core.customer_transactions` |
| 7 | **Classes / Seminars (Past & Future)** | `transaction` + `transactionLine` + `item` (`custitem_itemclasscode`, `custitem_start_date`, `custitem_end_date`) | `core.customer_classes` |
| 8 | **Staff Qual & Qualification** | `customer` cert/teaching dates (`custentity_*_cert_start`/`expire`, `custentity_levels_taught`, `custentity_year_first_taught`, `custentity_old_bi_classes_taught`, `custentity_old_ui_classes_taught`) + `MAP_customer_custentity_teacher`, `MAP_customer_custentity_teaching_assistant`, `MAP_customer_custentity_presenter`, `MAP_customer_custentity_course_available`, `MAP_customer_custentity_course_prospect`, `CUSTOMRECORD_STAFF_ACTIVITY_2` | `core.customer_qualifications` + `core.customer_role_mappings` |
| 9 | **Cert Cklist** | `CUSTOMRECORD_CUSTOMER_CERTIFICATION` + `CUSTOMRECORD_CERTIFICATION_CHECKLIST` + `CUSTOMRECORD_CLASS_CERTIFICATION` | `core.customer_certifications` |
| 10 | **Marketing** | `CustomerSubscriptions` + `CustomerCampaigns` + `customer` (`globalsubscriptionstatus`, `unsubscribe`, `custentity_unsubscribed_email`, `custentity_no_postal_promotions`, `custentity_holiday_card`, `custentity_hear_about_us`, `custentity_name_source`, `leadsource`, `custentity_bi_opt_out_upledger_only`, `custentity_ui_opt_out_barral_only`) | `core.customer_marketing` |
| 11 | **Access** | `customer` (`giveaccess`, `visits`, `firstvisit`, `lastvisit`, `lastpagevisited`, `clickstream`, `weblead`, `assignedwebsite`, `sourcewebsite`) | `core.customer_portal_access` |
| 12 | **Affiliation** | `customer` (`custentity_satellite`, `custentity_satellite_affiliation`, `custentity_affiliate_mgd_countries`, `custentity_association_member`, `custentity_contract_*`, `custentity_contr_*`) + `MAP_customer_custentity_satellite*` | `core.customer_affiliations` |
| 13 | **Mtg Site & Translation** | `CUSTOMRECORD_MEETING_SITE_DETAILS`, `custentity_seminar_location_preference`, `CUSTOMRECORD_EG_TRANSALATION_ITEM`, `MAP_customer_custentity_spoken_languages`, `MAP_customer_custentity_written_languages` | `core.customer_preferences` |
| 14 | **Bank Pmnt (Debit) & (Credit)** | `CUSTOMRECORD_2663_ENTITY_BANK_DETAILS` + `customer` (`custentity_2663_*`, `custentity_9572_*`, `custentity_9997_*`, `defaultbankaccount`) | `core.customer_bank_accounts` |
| 15 | **Notes, StickyNotes & Messages** | `CustomerNote`, `CUSTOMRECORD_STICK_NOTE`, `Message` | `core.customer_notes` + `core.customer_messages` |
| 16 | **Custom / Remaining Unmapped** | Remaining `custentity_*` / `MAP_*` metadata | `core.customer_custom_fields` *(or `custom_attributes` JSONB fallback for long-tail flags)* |

---

## 2. Next Step (Awaiting Your Approval)

If you approve this **normalized multi-table `core.*` design**:
1. I will create **Alembic migration `0002_customer_360_tables.py`** to add these separate `core.customer_*` tables (all linked to `core.customers(id)` via foreign key + unique source IDs).
2. I will update `Customer360Extractor` & loader to populate **every separate table** for `NS ID: 167` (`3458 Mariann Sisco`), so you can browse each section as its own clean table in **pgAdmin**!
