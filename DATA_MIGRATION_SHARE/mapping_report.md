# NetSuite to Zoho CRM Migration Mapping Report — Shoshanah Blaiss (`909082`)
> **Phase 1 & Phase 2 Deliverable (READ-ONLY Discovery — Zero Writes Performed)**
> Generated strictly from live NetSuite ODBC (`oa_columns` + record queries) and live Zoho CRM MCP (`ZohoCRM_getModules`, `ZohoCRM_getFields`, `ZohoCRM_getLayouts`).
## 1. Customer Summary & Discovery Counts
- **Match Check in NetSuite:** Searched `customer` for `Shoshanah Blaiss` -> **1 exact active match**.
- **NetSuite Internal ID (`customer.id`):** `909082`
- **NetSuite Entity ID (`customer.entityid`):** `432171`
- **Name (`customer.altname`):** `Shoshanah Blaiss` (`First: Shoshanah`, `Last: Blaiss`, `Title: CNM, IBCLC`)
- **Email:** `hello@binahbirth.com` | **Phone:** `678-362-7074`
- **Status:** `entitystatus = 13` (`Closed Won`), `stage = CUSTOMER`, `isinactive = F`
- **Existing Zoho CRM Check (via Zoho MCP Search):** **0 matches** in `Accounts` and `Contacts` (clean target).

### Related Record Counts Found in NetSuite (`id = 909082`)
| NetSuite Source | Record Count | Line Count | Notes |
| :--- | :---: | :---: | :--- |
| `customer` (Header) | 1 | — | 108 non-empty columns out of 279 total columns |
| `customeraddressbook` + `entityaddress` | 1 | — | `4395 Windsong Ct SW, Lilburn, GA 30047, US` (Default Billing & Shipping) |
| `CUSTOMRECORD_GS_LICENSE_INFORMATION` | 1 | — | License `RN196459`, State `10` (`GA`), Prof. Category `5` (`Counseling`) |
| `CustomerNote` (User Notes) | 4 | — | IDs: `309918`, `312075`, `313548`, `330078` |
| `transaction` — `CustInvc` (Invoices) | 7 | 33 | Includes Core-Pak `#688542` ($3,300 open), past classes, future `CCPB1` `#713626` |
| `transaction` — `CashSale` (Cash Sales) | 7 | 70 | Books, charts, kits, supplies purchased |
| `transaction` — `SalesOrd` (Sales Orders) | 4 | 24 | Product orders (`#130559`, `#131297`, `#133723`, `#135927`) |
| `transaction` — `Estimate` (Staff Activities) | 3 | 9 | TA/Instructor assignments (`#96396`, `#96397`, `#96398 VOID`) |
| `transaction` — `CustPymt` (Customer Payments) | 16 | 32 | Monthly $100 Core-Pak plan payments + invoice payments |
| `transaction` — `ItemShip` (Fulfillments) | 4 | 32 | Shipment fulfillments for the 4 Sales Orders |
| `transaction` — `CustCred` (Credit Memos) | 1 | 4 | `#9746` (-$17.50 overcharge credit) |
| `transaction` — `CustRfnd` (Customer Refunds) | 1 | 2 | -$17.50 refund linked to Credit Memo `#9746` |
| Derived: Past Completed Workshops | 3 | — | `CS1` (2025-12-04), `CS2` (2026-03-29), `SER1` (2026-07-23) + 1 non-curriculum `IAHP Starter Kit Member` |
| Derived: Future Student Workshops | 1 | — | `CCPB1` (2027-04-08, Invoice `#713626`) |
| `message` (Emails) | 56 | — | 49 unique email subjects (`0` `MessageFile` attachments) |
| `CustomerSubscriptions` | 5 | — | Marketing opt-in flags (Subscription IDs 1–5; 4 `'T'`, 1 `'F'`) |
| `MAP_customer_custentity_course_available` | 63 | — | NetSuite computed eligible course IDs |
| `MAP_customer_custentity_course_prospect` | 59 | — | NetSuite computed prospect course IDs |
| `MAP_customer_custentity_teaching_assistant` | 1 | — | Value ID `4` (`CUSTOMLIST_CLASS_TITLE`: `VAP:...` — flagged in Section 6) |
| `contact`, `task`, `calendarevent`, `phonecall`, `opportunity`, `CERTIFICATION`, `STUDY_GROUP_INFO`, `PEI` | 0 | — | Verified empty (`0` records) in NetSuite for `909082` |

### Mandatory Tracking Fields Audit (`NS_Internal_ID` & `NS_Raw_JSON`)
Checked all candidate target modules via Zoho CRM MCP (`ZohoCRM_getFields`):

| Zoho Module | `NS_Internal_ID` (Unique Text) | `NS_Raw_JSON` (Large Textarea) | Existing Partial Variants Found |
| :--- | :---: | :---: | :--- |
| `Accounts` | **MISSING** | **MISSING** | `Show_Netsuite` (boolean), `NS_Number` (text), `Net_Suite_ID` (text), `Internal_ID` (text) |
| `Contacts` | **MISSING** | **MISSING** | `Netsuite_Internal_ID` (text), `Netsuite_ID` (text) |
| `Products` | **MISSING** | **MISSING** | `Internal_ID` (integer), `Commissions_Earned` (currency), `Commissions_Invoice_Sent` (boolean) |
| `Invoices` | **MISSING** | **MISSING** | None |
| `Invoiced_Items` | **MISSING** | **MISSING** | None |
| `Sales_Orders` | **MISSING** | **MISSING** | `NetSuite_ID` (text), `Migrated_From_NetSuite` (boolean) |
| `Ordered_Items` | **MISSING** | **MISSING** | None |
| `Notes` | **MISSING** | **MISSING** | None |
| `Classes_Taken` | **MISSING** | **MISSING** | `Internal_ID` (text), `NetSuite_ID` (text) |
| `Future_Class_Registration` | **MISSING** | **MISSING** | None |
| `Staff_Activities` | **MISSING** | **MISSING** | `Internal_ID` (text), `NetSuite_ID` (text) |
| `Triggered_Emails` | **MISSING** | **MISSING** | None |
| `License_Information` | **MISSING** | **MISSING** | None |
| `Address_information` | **MISSING** | **MISSING** | None |

> **Action Required Before Phase 3/5:** Please create `NS_Internal_ID` (Single Line, Unique) and `NS_Raw_JSON` (Multi-Line Large) in the target modules above (especially `Accounts`, `Invoices`, `Sales_Orders`, `Classes_Taken`, `Future_Class_Registration`, `Staff_Activities`, `Triggered_Emails`, `Products`, and `Notes` if upsert/tracking is needed). We did **not** create them.

## 2. Table-Level Map (NetSuite -> Zoho CRM)
| NetSuite Table / Subset | Count | Zoho CRM Target Module | Relationship / Notes |
| :--- | :---: | :--- | :--- |
| `customer` | 1 | `Accounts` (`Peoples - Accounts Module`) | Master person/customer profile |
| `customeraddressbook` + `entityaddress` | 1 | `Accounts` Billing/Shipping + `Address_information` subform | Populates primary Billing/Shipping fields and subform row |
| `CUSTOMRECORD_GS_LICENSE_INFORMATION` | 1 | `Accounts.License_Information` (subform) | Embedded subform inside `Accounts` |
| `CustomerNote` | 4 | `Notes` | Linked to Account via `Parent_Id` (`$se_module='Accounts'`) |
| `transaction` (`CustInvc` + `CashSale`?) | 7 + 7 | `Invoices` (`Class Registrations`) | Customer billing transactions (`NEEDS_DECISION` on including `CashSale`) |
| `transactionline` (for Invoices) | 33 / 103 | `Invoices.Invoiced_Items` (subform) | Revenue/product lines only (skip zero-dollar Cost-of-Sales accounting lines) |
| `transaction` (`SalesOrd`) | 4 | `Sales_Orders` | Product/Merchandise orders linked to `Accounts` |
| `transactionline` (for Sales Orders) | 24 | `Sales_Orders.Ordered_Items` (subform) | Line items with `Product_Name`, `Quantity`, `List_Price` |
| `transaction` (`Estimate`) | 3 | `Staff_Activities` | Instructor / TA event assignments (`NEEDS_DECISION` on `VOID` record `#96398`) |
| `transactionline` + `item` (Past Classes) | 3 | `Classes_Taken` | Unique completed curriculum courses (`CS1`, `CS2`, `SER1`) |
| `transactionline` + `item` (Future Classes) | 1 | `Future_Class_Registration` | Upcoming student registration (`CCPB1`, start `2027-04-08`) |
| `message` | 56 | `Triggered_Emails` | Historical email log linked to `Accounts` (`People`), `"trigger": []` |
| `item` (37 distinct referenced items) | 37 | `Products` | Lookup dependency for `Invoiced_Items`, `Ordered_Items`, `Classes_Taken`, `Future_Class_Registration` |
| `transaction` (`CustPymt`, `ItemShip`, `CustCred`, `CustRfnd`) | 22 | `Accounts.NS_Raw_JSON` (Archive) | No Payments/Shipments/CreditMemo/Refund module in Zoho CRM |
| `CustomerSubscriptions` | 5 | `Accounts.NS_Raw_JSON` (Archive) | Marketing opt-in flags (CRM `Subscriptions__s` is Zoho Billing paid plans) |
| `MAP_customer_custentity_course_*` | 63 + 59 | `Accounts.NS_Raw_JSON` (Archive) | No equivalent computed course eligibility fields in CRM `Accounts` |
| `MAP_customer_custentity_teaching_assistant` | 1 | `Accounts.Qualified_to_TA` | `NEEDS_DECISION`: ID `4` (`VAP` vs `CS1` check) |

## 3 & 4. Field-Level Mappings (Including All 108 Non-Empty `customer` Fields)
**Summary of `mapping.csv` (`172` total mapped rows):** `MAPPED`: 104, `NEEDS_DECISION`: 3, `NO_ZOHO_FIELD`: 61, `PICKLIST_MISMATCH`: 2, `READ_ONLY_TARGET`: 1, `TYPE_MISMATCH`: 1

> *Note on empty columns:* The `customer` table has 279 total columns; 171 are `NULL`/empty for `909082` and have no data to migrate. All **108 non-empty** `customer` fields are listed below in full.

### Table: `customer` (108 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `alcoholrecipienttype` | `CONSUMER` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `altname` | `Shoshanah Blaiss` | `Accounts.Name1` | str(val) | **MAPPED** |
| `balancesearch` | `2000.0` | `Accounts.Current_Balance` | float(val) | **MAPPED** |
| `clickstream` | `Online Learning Programs and Workshops > Audio and Visual - Online Videos > Online Learning Programs` | `Accounts.Clickstream` | str(val) | **MAPPED** |
| `consolbalancesearch` | `2000.0` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `consoldaysoverduesearch` | `391` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `consoldepositbalancesearch` | `0.0` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `consoloverduebalancesearch` | `2000.0` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `consolunbilledorderssearch` | `0.0` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `creditholdoverride` | `AUTO` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `currency` | `1` | `Accounts.Currency` | 1 -> 'USD' | **MAPPED** |
| `custentity1` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `custentity_2663_customer_refund` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `custentity_2663_direct_debit` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `custentity_authored_articles` | `F` | `Accounts.Authored_Articles` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_authored_book` | `F` | `Accounts.Authored_Book` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_bad_address` | `F` | `Accounts.Bad_Address` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_bad_email_address` | `F` | `Accounts.Bad_Email_Address` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_bi_opt_out_upledger_only` | `F` | `Accounts.BI_OPT_OUT_Only_UI` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_birthday_acknowledgment` | `F` | `Accounts.Birthday_Card` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_can_teach_30` | `F` | `Accounts.Can_Teach_30` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_course_available` | `4, 5, 6, 10, 25, 26, 27, 29, 46, 48, 50, 54, 63, 64, 69, 71, 78, 84, 85, 88, 140, 146, 193, 196, 206` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `custentity_course_prospect` | `6, 10, 26, 27, 29, 46, 48, 50, 54, 63, 64, 69, 71, 78, 84, 85, 88, 140, 146, 193, 196, 206, 207, 208` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `custentity_cs_certified_by_satellite` | `F` | `Accounts.Certified_by_Satellite` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_developed_bi_curric` | `F` | `Accounts.Developed_Curric` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_free_ns1_drawing_entry` | `F` | `Accounts.Free_NM1_Drawing_Entry` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_free_vm1_drawing_entry` | `F` | `Accounts.Free_VM1_Drawing_Entry` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_iahe_iahp_auto_renew` | `F` | `Accounts.IAHP_Auto_Renew` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_is_customer_therapist` | `1` | `Accounts.Therapist_Level` | 1 -> 'Licensed Therapist or Therapy Student' | **MAPPED** |
| `custentity_lccho_handson_passed` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `custentity_me_sc_surcharge_exempted` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `custentity_medallion_expiry_date` | `2026-11-24 00:00:00` | `Accounts.Medallion_Expiry_Date` | YYYY-MM-DD | **MAPPED** |
| `custentity_nickname` | `Shoshanah` | `Accounts.Nickname` | str(val) | **MAPPED** |
| `custentity_no_postal_promotions` | `F` | `Accounts.No_Postal_Promotions` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_olv_cscorepak_access_date` | `2026-02-03 00:00:00` | `Accounts.OLV_CS_Core_Pak_Access_Date` | YYYY-MM-DD | **MAPPED** |
| `custentity_preferred_pronoun` | `1` | `Accounts.Pronoun_Gender` | 1 ('she/her/hers') -> 'She/Her/Hers' (case normalization) | **MAPPED** |
| `custentity_professional_title` | `CNM, IBCLC` | `Accounts.Professional_Title3` | str(val) | **MAPPED** |
| `custentity_teaching_assistant` | `4` | `Accounts.Qualified_to_TA` | Verified ID '4' == Class_Codes.Internal_ID '4' ('CS1' -> 7422881000003678431) | **MAPPED** |
| `custentity_ui_opt_out_barral_only` | `F` | `Accounts.UI_OPT_OUT_Only_BI` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentity_unsubscribed_email` | `F` | `Accounts.Unsubscribed_From_Email` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custentitycsm_2009_drawing` | `F` | `Accounts.CSM_2009_Drawing` | 'T' -> True, 'F' -> False | **MAPPED** |
| `custpartnerrolesforsearch` | `1001` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `dateclosed` | `2025-11-06 03:29:31` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `dateconversion` | `2025-11-05 19:29:31` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `datecreated` | `2025-11-05 03:43:04` | `Accounts.Date_Created_in_NS` | ISO-8601 datetime | **MAPPED** |
| `dategrosslead` | `2025-11-04 19:43:04` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `daysoverduesearch` | `391` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `defaultbillingaddress` | `2250316` | `Accounts` | Resolved via separate customeraddressbook query -> Accounts Billing & Address_information | **MAPPED** |
| `defaultshippingaddress` | `2250316` | `Accounts` | Resolved via separate customeraddressbook query -> Accounts Shipping & Address_information | **MAPPED** |
| `depositbalancesearch` | `0.0` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `displaysymbol` | `$` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `duplicate` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `email` | `hello@binahbirth.com` | `Accounts.Email` | str(val).strip() | **MAPPED** |
| `emailpreference` | `DEFAULT` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `emailtransactions` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `entityid` | `432171` | `Accounts.Net_Suite_ID` | str(val) (user-designated unique NetSuite ID) | **MAPPED** |
| `entitynumber` | `432171` | `Accounts.NS_Number` | str(val) | **MAPPED** |
| `entitystatus` | `13` | `Accounts.Status2` | 13 ('Closed Won') + stage='CUSTOMER' -> 'CUSTOMER-Closed Won' | **MAPPED** |
| `entitytitle` | `432171 Shoshanah Blaiss` | `Accounts.Account_Name` | str(val) ('432171 Shoshanah Blaiss' matching NetSuite exactly per #2) | **MAPPED** |
| `faxtransactions` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `firstname` | `Shoshanah` | `Accounts.First_Name` | str(val) | **MAPPED** |
| `firstorderdate` | `2025-11-05 00:00:00` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `firstsaledate` | `2025-11-05 00:00:00` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `firstsaleperiod` | `327` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `firstvisit` | `2025-11-04 03:06:03` | `Accounts.Date_of_First_Visit` | YYYY-MM-DD | **MAPPED** |
| `fullname` | `432171 Shoshanah Blaiss` | `Accounts` | Duplicate of entitytitle -> NS_Raw_JSON | **NO_ZOHO_FIELD** |
| `giveaccess` | `T` | `Accounts.Portal_Invite` | 'T' -> True, 'F' -> False | **MAPPED** |
| `globalsubscriptionstatus` | `1` | `Accounts.Global_Subscription_Status` | NS 1 ('Soft Opt-In') -> pass value per #8 (flag picklist to add in CRM) + save in NS_Raw_JSON | **PICKLIST_MISMATCH** |
| `id` | `909082` | `Accounts.Internal_ID` | str(val); also target unique NS_Internal_ID if created (user chose Net_Suite_ID as unique key) | **MAPPED** |
| `isbudgetapproved` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `isexplicitconversion` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `isinactive` | `F` | `Accounts.Inactive` | 'F' -> False, 'T' -> True (also Profile_Status: 'Active'/'Inactive') | **MAPPED** |
| `isjob` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `isperson` | `T` | `Accounts.Type` | 'T' -> 'Individual', 'F' -> 'Company' | **MAPPED** |
| `lastmodifieddate` | `2026-11-30 15:26:48` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `lastname` | `Blaiss` | `Accounts.Books_Last_Name` | str(val) | **MAPPED** |
| `lastorderdate` | `2026-07-25 00:00:00` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `lastpagevisited` | `Seminar Locator` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `lastsaledate` | `2026-07-27 00:00:00` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `lastsaleperiod` | `339` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `lastvisit` | `2025-12-07 16:58:21` | `Accounts.Date_of_Last_Visit` | YYYY-MM-DD | **MAPPED** |
| `monthlyclosing` | `31` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `oncredithold` | `T` | `Accounts.On_Credit_Hold` | 'T' -> True, 'F' -> False | **MAPPED** |
| `overduebalancesearch` | `2000.0` | `Accounts.Past_Due_Balance` | float(val) | **MAPPED** |
| `overridecurrencyformat` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `phone` | `678-362-7074` | `Accounts.Phone` | str(val) | **MAPPED** |
| `printtransactions` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `probability` | `1.0` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `receivablesaccount` | `-10` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `referrer` | `https://www.upledger.com/` | `Accounts.Referrer1` | str(val) | **MAPPED** |
| `searchstage` | `Customer` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `shipcomplete` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `shippingcarrier` | `nonups` | `Accounts.rd_Party_Shipping_Carrier` | NS 'nonups' -> pass value per #8 (flag picklist to add in CRM) + save in NS_Raw_JSON | **PICKLIST_MISMATCH** |
| `shippingitem` | `171` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `sourcewebsite` | `1` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `stage` | `CUSTOMER` | `Accounts.Customer_Level2` | 'CUSTOMER' -> 'Customer' | **MAPPED** |
| `startdate` | `2026-09-18 00:00:00` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `subsidiary` | `1` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `symbolplacement` | `1` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `taxable` | `T` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `taxexempt` | `F` | `Accounts.Tax_Exempt` | 'T' -> True, 'F' -> False | **MAPPED** |
| `taxrounding` | `OFF` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `thirdpartycountry` | `US` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `toplevelparent` | `909082` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `unbilledorderssearch` | `0.0` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `unsubscribe` | `F` | `Accounts.NS_Raw_JSON` | Store in NS_Raw_JSON (no equivalent Zoho field) | **NO_ZOHO_FIELD** |
| `visits` | `14` | `Accounts.Number_of_Visits` | int(val) | **MAPPED** |
| `weblead` | `T` | `Accounts.Web_Lead` | 'T' -> 'Yes', 'F' -> 'No' | **MAPPED** |

### Table: `customeraddressbook` (4 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `internalid` | `1179996` | `Accounts.Address_information.NetSuite_ID` | Unique row ID stored in NS_Raw_JSON if missing | **MAPPED** |
| `defaultbilling` | `T` | `Accounts.Default_Billing_Address` | 'T' -> True; copies address to Billing_Address_1, Billing_City1, Billing_State_Province1, Billing_Zip2, Country | **MAPPED** |
| `defaultshipping` | `T` | `Accounts.Default_Shipping_Address` | 'T' -> True; copies address to Shipping_Address1, Shipping_City1, Shipping_State_Province, Shipping_Zip, Shipping_Country1 | **MAPPED** |
| `label` | `4395 Windsong Ct SW` | `Accounts.Address_information.Label` | isresidential='T' -> 'Residential' (raw street label saved in NS_Raw_JSON) | **MAPPED** |

### Table: `customeraddressbookentityaddress` (6 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `addr1` | `4395 Windsong Ct SW` | `Accounts.Billing_Address_1 / Shipping_Address1` | Direct copy (also Address_information.Billing_Address_1) | **MAPPED** |
| `city` | `Lilburn` | `Accounts.Billing_City1 / Shipping_City1` | Direct copy (also Address_information.Billing_City) | **MAPPED** |
| `state` | `GA` | `Accounts.Billing_State_Province1 / Shipping_State_Province` | Direct copy (also Address_information.IAHP_State_Province1) | **MAPPED** |
| `zip` | `30047` | `Accounts.Billing_Zip2 / Shipping_Zip` | Direct copy (also Address_information.Billing_Zip) | **MAPPED** |
| `country` | `US` | `Accounts.Country / Shipping_Country1` | 'US' -> 'United States' (also Address_information.Billing_Country) | **MAPPED** |
| `addressee` | `Shoshanah Blaiss` | `Accounts.Billing_Addressee_ATTN_Name / Shipping_Addressee_ATTN_Name` | Direct copy | **MAPPED** |

### Table: `CUSTOMRECORD_GS_LICENSE_INFORMATION` (6 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `8206` | `Accounts.License_Information.License_Notes` | Subform row NS ID embedded/archived | **MAPPED** |
| `custrecord_gs_customer` | `909082` | `Accounts.License_Information.Parent_Id` | Resolve Account Zoho ID by Net_Suite_ID | **MAPPED** |
| `custrecord_gs_license_number` | `RN196459` | `Accounts.License_Information.License_Number` | Direct copy | **MAPPED** |
| `custrecord_gs_state` | `10 (GA)` | `Accounts.License_Information.State` | Resolve state.id (10) -> state.shortname ('GA') | **MAPPED** |
| `custrecord_gs_professional_category` | `5 (Counseling)` | `Accounts.License_Information.Professional_Category` | Resolve CUSTOMLIST_IHAE_PROFESSIONS id (5) -> 'Counseling' | **MAPPED** |
| `custrecord_gs_expire_date` | `None` | `Accounts.License_Information.Expiry_Date` | YYYY-MM-DD if not null | **MAPPED** |

### Table: `CustomerNote` (7 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `309918` | `Notes.Note_Content` | Embed '[NS_Note_ID:309918]' in Note_Content for idempotent duplicate check (Notes has no upsert) | **MAPPED** |
| `entity` | `909082` | `Notes.Parent_Id` | Lookup Account Zoho ID + $se_module='Accounts' | **MAPPED** |
| `title` | `Refund Completed` | `Notes.Note_Title` | Direct copy (fallback 'NetSuite Note' if blank) | **MAPPED** |
| `note` | `Completed $17.50 for Overcharge...` | `Notes.Note_Content` | Prepend metadata: '[NS_Note_ID:<id> \| Date \| Author \| Type]\n{note}' | **MAPPED** |
| `notedate` | `2025-12-11 18:34:00` | `Notes.Note_Content` | Embedded in Note_Content (Created_Time is system read-only) | **READ_ONLY_TARGET** |
| `author` | `398398 (Tara Keller)` | `Notes.Note_Content` | Resolve employee.entityid and embed in Note_Content (Owner requires CRM User ID) | **NO_ZOHO_FIELD** |
| `notetype` | `21 (Refund Related)` | `Notes.Note_Content` | Resolve NoteType.name and embed in Note_Content | **NO_ZOHO_FIELD** |

### Table: `transaction (CustInvc/CashSale)` (8 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `7571304` | `Invoices.Books_Invoice_ID` | Store 'NS-{id}' / '{tranid}' for dedup (Invoices lacks NetSuite_ID/NS_Internal_ID); mirror to Zoho Finance if enabled | **NEEDS_DECISION** |
| `entity` | `909082` | `Invoices.Account_Name` | Lookup Account Zoho ID | **MAPPED** |
| `tranid` | `713626` | `Invoices.Subject` | Subject='{entityid} - {type} #{tranid}', Books_Invoice_ID='{tranid}' | **MAPPED** |
| `trandate` | `2026-07-25` | `Invoices.Invoice_Date` | YYYY-MM-DD | **MAPPED** |
| `foreigntotal` | `695.0` | `Invoices.Payment_Made / Balance_Due` | If status in ('B','C') -> Payment_Made=foreigntotal, Balance_Due=0; else Balance_Due=foreigntotal | **MAPPED** |
| `status` | `A / B / C` | `Invoices.Status / Payment_Status` | NS 'A'->Status='Created'/Payment_Status='Partially Paid'; NS 'B'/'C'->Status='Completed'/Payment_Status='Fully Paid' | **MAPPED** |
| `memo` | `\| CCPB1 04.08-11.27 CHA \|` | `Invoices.Memo` | Direct copy | **MAPPED** |
| `type` | `CashSale (7) + CustInvc (7)` | `Invoices.Description` | Load all 14 (7 CustInvc + 7 CashSale) per #5; How_Did_You_Hear_About_Us='Website' | **MAPPED** |

### Table: `transactionline (CustInvc/CashSale)` (4 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `item` | `26828 (CCPB1)` | `Invoices.Invoiced_Items.Product_Name` | Upsert/lookup Zoho Product by Internal_ID (exclude Cost-of-Sales & tax/zero lines) | **MAPPED** |
| `quantity` | `-1.0` | `Invoices.Invoiced_Items` | Invoiced_Items has no Quantity field; qty reflected in Description/NS_Raw_JSON | **TYPE_MISMATCH** |
| `rate` | `695.0` | `Invoices.Invoiced_Items.List_Price` | abs(float(foreignamount or rate)) | **MAPPED** |
| `memo` | `Hospital trials...` | `Invoices.Invoiced_Items.Description` | Direct copy | **MAPPED** |

### Table: `transaction (SalesOrd)` (5 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `7571302` | `Sales_Orders.NetSuite_ID` | Store str(id) in Sales_Orders.NetSuite_ID | **MAPPED** |
| `entity` | `909082` | `Sales_Orders.Account_Name` | Lookup Account Zoho ID | **MAPPED** |
| `tranid` | `135927` | `Sales_Orders.Subject / Books_Sales_Order_ID` | Subject='{entityid} - SO #{tranid}', Books_Sales_Order_ID='{tranid}', Migrated_From_NetSuite=True | **MAPPED** |
| `status` | `G (Billed)` | `Sales_Orders.Status` | 'G' -> 'Delivered' | **MAPPED** |
| `memo` | `FS Req Met` | `Sales_Orders.Memo` | Direct copy | **MAPPED** |

### Table: `transactionline (SalesOrd)` (3 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `item` | `908 (A20DIS)` | `Sales_Orders.Ordered_Items.Product_Name` | Upsert/lookup Product by Internal_ID | **MAPPED** |
| `quantity` | `-1.0` | `Sales_Orders.Ordered_Items.Quantity` | abs(float(quantity)) | **MAPPED** |
| `rate` | `394.0` | `Sales_Orders.Ordered_Items.List_Price` | abs(float(rate)) | **MAPPED** |

### Table: `transaction (Estimate)` (6 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `7635638` | `Staff_Activities.NetSuite_ID` | Store str(id) in NetSuite_ID, str(tranid) in Internal_ID | **MAPPED** |
| `entity` | `909082` | `Staff_Activities.Customer` | Lookup Account Zoho ID | **MAPPED** |
| `tranid` | `96396` | `Staff_Activities.Name` | Name='{tranid} - {memo}' | **MAPPED** |
| `trandate` | `2026-09-18` | `Staff_Activities.Date` | YYYY-MM-DD | **MAPPED** |
| `status` | `B / A / V` | `Staff_Activities.Status` | 'B'->'Registered', 'A'->'Interested', 'V'->'Void' (load all 3 including #96398 VOID per #5) | **MAPPED** |
| `memo` | `\| CS1 12.03-06.26 ATL \|` | `Staff_Activities.Memo` | Direct copy | **MAPPED** |

### Table: `transactionline (Estimate)` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `item (start/end)` | `23729 (2026-12-03..06)` | `Staff_Activities.Start_Date / End_Date / Class` | Extract from item table; lookup Products Class | **MAPPED** |

### Table: `transaction (CustPymt)` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `all (16 rows)` | `767826 ($100.00)` | `Accounts.NS_Raw_JSON` | Archive in Account NS_Raw_JSON (+ optionally push to Zoho Books / Zoho Finance) | **NEEDS_DECISION** |

### Table: `transaction (ItemShip)` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `all (4 rows)` | `107239` | `Accounts.NS_Raw_JSON` | No Item Fulfillment module in CRM -> archive in Account NS_Raw_JSON | **NO_ZOHO_FIELD** |

### Table: `transaction (CustCred/CustRfnd)` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `all (2 rows)` | `9746 (-$17.50)` | `Accounts.NS_Raw_JSON` | Archive in Account NS_Raw_JSON (+ optionally push to Zoho Books Credit Notes / Refunds) | **NEEDS_DECISION** |

### Table: `transactionline+item (Past Workshop)` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `custitem_itemclasscode` | `CS1, CS2, SER1` | `Classes_Taken.Class / Class_Code / Registration_Date / Completed_Date / Status / NetSuite_ID` | Per #6: fill BOTH Class (Products) AND Class_Code (Class_Codes), dates & Status='Completed'; exclude IAHP Member | **MAPPED** |

### Table: `transactionline+item (Future Workshop)` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `custitem_itemclasscode` | `CCPB1 (2027-04-08)` | `Future_Class_Registration.Name / People / Class / Class_Code / Class_Start_Date / Registration_Date / Invoice` | Per #6: fill Class (Products), Class_Code (Class_Codes), Class_Start_Date, Registration_Date & Invoice lookup | **MAPPED** |

### Table: `message` (5 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `20459320` | `Triggered_Emails.Template` | Embed '[NS_Msg_ID:20459320]' in Template for idempotency (Triggered_Emails lacks NetSuite_ID) | **MAPPED** |
| `entity/recipient` | `909082` | `Triggered_Emails.People` | Lookup Account Zoho ID | **MAPPED** |
| `subject` | `Upledger Seminar Registration...` | `Triggered_Emails.Name` | Format '{entityid} - {subject}' (max 120 chars) | **MAPPED** |
| `datetime` | `2026-11-30 23:26:47` | `Triggered_Emails.Sent_Date` | Extract YYYY-MM-DD | **MAPPED** |
| `incoming` | `F / T` | `Triggered_Emails.Status` | Map all historical messages to 'Sent' (CRM only allows 'Sent','Failed') | **MAPPED** |

### Table: `CustomerSubscriptions` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `subscription / subscribed` | `1..5 (4 T, 1 F)` | `Accounts.NS_Raw_JSON` | CRM Subscriptions__s is Zoho Billing paid plans, NOT email opt-in flags -> store in NS_Raw_JSON | **NO_ZOHO_FIELD** |

### Table: `MAP_customer_custentity_course_available` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `maptwo (63 rows)` | `63 list IDs` | `Accounts.NS_Raw_JSON` | No Course Available field in Zoho Accounts -> store in NS_Raw_JSON | **NO_ZOHO_FIELD** |

### Table: `MAP_customer_custentity_course_prospect` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `maptwo (59 rows)` | `59 list IDs` | `Accounts.NS_Raw_JSON` | No Course Prospect field in Zoho Accounts -> store in NS_Raw_JSON | **NO_ZOHO_FIELD** |

### Table: `MAP_customer_custentity_teaching_assistant` (1 rows)
| NetSuite Column | Sample Value (`909082`) | Zoho Module.Field | Transform Rule | Status |
| :--- | :--- | :--- | :--- | :--- |
| `maptwo (1 row)` | `4 (CS1)` | `Accounts.Qualified_to_TA` | Verified Class_Codes.Internal_ID '4' == CS1 (7422881000003678431) per #7 | **MAPPED** |

## 5. Unmapped Fields (`NS_Raw_JSON`), Picklist Translations, Lookups & Load Order
### A. Fields Without Zoho Equivalent (`NO_ZOHO_FIELD` -> `NS_Raw_JSON`)
- **Customer internal/audit/system fields (`55+` columns on `customer`):** `alcoholrecipienttype`, `consol*`, `custpartnerrolesforsearch`, `dateclosed`, `dateconversion`, `dategrosslead`, `daysoverduesearch`, `displaysymbol`, `duplicate`, `emailpreference`, `emailtransactions`, `faxtransactions`, `firstorderdate`, `firstsaledate`, `firstsaleperiod`, `isbudgetapproved`, `isexplicitconversion`, `isjob`, `lastmodifieddate`, `lastorderdate`, `lastpagevisited`, `lastsaledate`, `lastsaleperiod`, `monthlyclosing`, `overridecurrencyformat`, `printtransactions`, `probability`, `receivablesaccount`, `searchstage`, `shipcomplete`, `shippingitem`, `sourcewebsite`, `startdate`, `subsidiary`, `symbolplacement`, `taxable`, `taxrounding`, `thirdpartycountry`, `toplevelparent`, `unbilledorderssearch`, `unsubscribe`, `custentity1`, `custentity_2663_*`, `custentity_lccho_handson_passed`, `custentity_me_sc_surcharge_exempted`.
- **Computed & Related Archive Objects:** `CustomerSubscriptions` (5 rows), `MAP_customer_custentity_course_available` (63), `MAP_customer_custentity_course_prospect` (59), `CustPymt` (16), `ItemShip` (4), `CustCred` (1), `CustRfnd` (1).

### B. Picklist Translations Required
| Module.Field | NetSuite Value | Zoho CRM Target Value | Status / Issue |
| :--- | :--- | :--- | :--- |
| `Accounts.Type` | `'T'` (`isperson`) | `'Individual'` | Clean map |
| `Accounts.Status2` | `13` (`Closed Won`) + `CUSTOMER` | `'CUSTOMER-Closed Won'` | Clean map |
| `Accounts.Customer_Level2` | `'CUSTOMER'` | `'Customer'` | Clean map |
| `Accounts.Pronoun_Gender` | `1` (`'she/her/hers'`) | `'She/Her/Hers'` | Case-normalized |
| `Accounts.Web_Lead` | `'T'` | `'Yes'` | Boolean -> Picklist |
| `Accounts.Country` / `Shipping_Country1` | `'US'` | `'United States'` | **PICKLIST_MISMATCH**: ISO-2 -> Full Country Name |
| `Accounts.Global_Subscription_Status` | `1` (`Soft Opt-In`) | *CRM only has `Option 1; Option 2`* | **PICKLIST_MISMATCH**: Placeholder options in CRM! |
| `Accounts.rd_Party_Shipping_Carrier` | `'nonups'` | *CRM only has `FedEx; UPS; USPS`* | **PICKLIST_MISMATCH**: Unmappable `'nonups'` |
| `Accounts.Therapist_Level` | `1` (`Licensed Therapist or Therapy Student`) | `'Licensed Therapist or Therapy Student'` vs `'Licensed Therapist / Student'` | **NEEDS_DECISION** |
| `Accounts.Address_information.Label` | `'4395 Windsong Ct SW'` | *CRM only has `IAHE; IAHP; Residential`* | **PICKLIST_MISMATCH**: Default to `'Residential'`? |
| `Invoices.Payment_Status` | `'B'`/`'C'` (Paid) / `'A'` (Open) | *CRM only has `Fully Paid; Partially Paid`* | **PICKLIST_MISMATCH**: `'A'` has `$3,300` total / `$2,000` balance (`'Partially Paid'` fits!) |
| `Sales_Orders.Status` | `'G'` (`Billed`) | `'Delivered'` (or `'Approved'`) | **PICKLIST_MISMATCH** |
| `Triggered_Emails.Status` | `incoming='T'`/`'F'` | *CRM only has `Sent; Failed`* | **PICKLIST_MISMATCH**: Map all historical to `'Sent'` |

### C. Lookup Dependencies & Exact Load Order (Parents Before Children)
1. **Level 0 (Catalog / Master References):**
   - `Class_Codes` (`CS1`, `CS2`, `SER1`, `CCPB1` — verify existence via COQL/MCP)
   - `Products` (37 distinct NetSuite `item` IDs referenced by `909082`'s orders/invoices/classes — upsert/verify before loading Invoices & Sales Orders)
2. **Level 1 (Parent Account):**
   - `Accounts` (`432171 - Shoshanah Blaiss`), including embedded `Address_information` and `License_Information` subforms + `NS_Raw_JSON`
3. **Level 2 (Optional Primary Contact + Child Academic/Activity/Email/Note/Order Modules):**
   - `Contacts` *(if approved in Section 6)* -> parent: `Accounts`
   - `Sales_Orders` (4 headers + `Ordered_Items` subform) -> parents: `Accounts`, `Products`
   - `Invoices` (`7` `CustInvc` + optional `7` `CashSale` + `Invoiced_Items` subform) -> parents: `Accounts`, `Products`
   - `Staff_Activities` (2 active or 3 total `Estimate` rows) -> parents: `Accounts`, `Products`
   - `Classes_Taken` (3 completed courses: `CS1`, `CS2`, `SER1`) -> parents: `Accounts`, `Class_Codes`, `Products`
   - `Notes` (4 `CustomerNote` records) -> parent: `Accounts`
   - `Triggered_Emails` (56 `message` records) -> parent: `Accounts`
4. **Level 3 (Grandchild / Cross-Linked Records):**
   - `Future_Class_Registration` (1 future course: `CCPB1`) -> parents: `Accounts`, `Class_Codes`, `Products`, `Invoices` (`#713626`)

## 6. NEEDS_DECISION — Items Requiring Your Approval Before Phase 3
### 1. Missing `NS_Internal_ID` & `NS_Raw_JSON` Fields
- **Finding:** Every target module currently lacks `NS_Internal_ID` (unique text) and `NS_Raw_JSON` (large textarea). Phase 3 rule #2 requires `duplicate_check_fields=["NS_Internal_ID"]` for upserts.
- **Recommendation:** Please create `NS_Internal_ID` (unique single-line) and `NS_Raw_JSON` (multi-line large) on `Accounts`, `Contacts`, `Products`, `Invoices`, `Sales_Orders`, `Classes_Taken`, `Future_Class_Registration`, `Staff_Activities`, `Triggered_Emails` (and `Notes` if desired, or confirm embedding `[NS_Note_ID:<id>]` for `Notes`).

### 2. `Accounts.Account_Name` Format
- **Finding:** NetSuite `entitytitle` is `'432171 Shoshanah Blaiss'`, while existing CRM convention (Mariann Sisco) uses `'3458 - Mariann Sisco'`.
- **Recommendation:** Use `'432171 - Shoshanah Blaiss'` to match existing CRM standard.

### 3. Create a Primary `Contacts` Record?
- **Finding:** In NetSuite, `contact` count for `909082` is `0` (`isperson='T'`). However, Zoho CRM has a `Contacts` module and `Sales_Orders`/`Invoices` often link a Contact.
- **Recommendation:** Keep `Contacts = 0` to mirror NetSuite 1:1 (since `contact` table has 0 rows), OR confirm if you want 1 synthesized Primary Contact for Shoshanah Blaiss.

### 4. Include `CashSale` (7) in `Invoices` (Class Registrations)?
- **Finding:** `909082` has `7` `CustInvc` (workshops & Core-Pak) and `7` `CashSale` (books/merchandise).
- **Recommendation:** Load all `14` (`CustInvc` + `CashSale`) into `Invoices` with revenue lines in `Invoiced_Items` (excluding zero-dollar Cost-of-Sales accounting lines), OR limit to `7` `CustInvc` only.

### 5. Mandatory `Invoices.How_Did_You_Hear_About_Us` & `Invoiced_Items` Missing `Quantity`
- **Finding:** `Invoices.How_Did_You_Hear_About_Us` is mandatory (`required=True`) in Zoho CRM, but `909082` has no source value in NetSuite (`weblead='T'` only). Also, `Invoiced_Items` has no `Quantity` field (only `List_Price`).
- **Recommendation:** Set `How_Did_You_Hear_About_Us = 'Website'` (since `weblead='T'`, `referrer='upledger.com'`) and set `Invoiced_Items.List_Price = abs(foreignamount)` per revenue line.

### 6. `Estimate` `#96398` (`VOID`) in `Staff_Activities`
- **Finding:** `909082` has 3 `Estimate` transactions: `#96396` (status `B`), `#96397` (status `A`), and `#96398` (`status='V'`, `memo='VOID'`).
- **Recommendation:** Load all 3 with `#96398` mapped to `Status='Void'` for full auditability, OR skip `VOID` `#96398` (loading 2).

### 7. `Classes_Taken` Exclusion of `IAHP Starter Kit Member`
- **Finding:** Invoice `#690828` has item `IAHP Starter Kit Member` (`custitem_itemclasscode = 'IAHP Member'`, no start/end date). NetSuite Saved Search 807 excludes membership/non-course items.
- **Recommendation:** Exclude `'IAHP Member'` so `Classes_Taken` has the **3** genuine completed workshops (`CS1`, `CS2`, `SER1`).

### 8. `MAP_customer_custentity_teaching_assistant` (`maptwo = 4`)
- **Finding:** Table maps `909082` -> ID `4`. In `CUSTOMLIST_CLASS_TITLE`, ID `4` is `'VAP: Visceral Applications...'`, even though Shoshanah's coursework/emails are all CST (`CS1`, `CS2`, `SER1`, `CCPB1`).
- **Recommendation:** Verify in NetSuite UI what shows under Teaching Assistant for `432171` before mapping to `Accounts.Qualified_to_TA`, or archive raw ID `4` in `NS_Raw_JSON` until confirmed.

### 9. Picklist Translations (`Global_Subscription_Status`, `Therapist_Level`, `rd_Party_Shipping_Carrier`, `Address.Label`)
- **Finding:** `Accounts.Global_Subscription_Status` only has `Option 1; Option 2`; `rd_Party_Shipping_Carrier` lacks `'nonups'`; `Address_information.Label` only allows `IAHE; IAHP; Residential`.
- **Recommendation:** Skip `Global_Subscription_Status` & `rd_Party_Shipping_Carrier` (keep raw values in `NS_Raw_JSON`), use `'Licensed Therapist or Therapy Student'` for `Therapist_Level`, and set `Address_information.Label = 'Residential'` (since `isresidential='T'`).

---
**STOPPED AT END OF PHASE 2.** Waiting for your review, creation of `NS_Internal_ID` / `NS_Raw_JSON` (or confirmation of alternate field strategy), and reply **`approved`** before writing Phase 3 code.
