import os
import sys
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# Load V9 Excel
v9_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\new netsuite  excel V9.xlsx'
wb_v9 = openpyxl.load_workbook(v9_path, data_only=True)

out_wb = openpyxl.Workbook()

# Styling
title_font = Font(name="Calibri", size=13, bold=True, color="1F497D")
header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
regular_font = Font(name="Calibri", size=10)
bold_font = Font(name="Calibri", size=10, bold=True)
thin_border = Border(
    left=Side(style='thin', color='D9D9D9'),
    right=Side(style='thin', color='D9D9D9'),
    top=Side(style='thin', color='D9D9D9'),
    bottom=Side(style='thin', color='D9D9D9')
)

# Sheet 1: Mappings to Remove in Code (DO NOT DELETE FROM ZOHO)
ws1 = out_wb.active
ws1.title = "Mappings to Remove (Code Only)"
ws1.views.sheetView[0].showGridLines = True

headers1 = [
    "Module",
    "NetSuite Field ID",
    "NetSuite Field Name",
    "Zoho Field Label (DO NOT DELETE)",
    "Zoho CRM API Name",
    "Active NetSuite Field Using This Zoho Field",
    "Toni Lee / Client Instruction",
    "Technical Action for Migration Team"
]
ws1.append(headers1)
h1_fill = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")
for col in range(1, len(headers1) + 1):
    c = ws1.cell(row=1, column=col)
    c.fill = h1_fill
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

remove_mapping_data = [
    [
        "Customers to Accounts",
        "custentity_cs_ped_ob_diplomate_cert_exp",
        "Cs Ped Ob Diplomate Cert Exp (Custom)",
        "CS Diplomate Expires",
        "CS_Diplomate_Cert_Expires",
        "custentity_cs_diplomate_cert_expiration (Row 198)",
        "Not Bringing Over to Zoho - IGNORE | CS Diplomate Expires - NO - REMOVE MAPPING",
        "DO NOT DELETE from Zoho CRM! Zoho field is actively mapped from Row 198. Action: In migrator.py, remove the mapping for custentity_cs_ped_ob_diplomate_cert_exp."
    ],
    [
        "Customers to Accounts",
        "custentity_cs_ped_ob_diplomate_cert_star",
        "Cs Ped Ob Diplomate Cert Star (Custom)",
        "CS Diplomate Started",
        "CS_Diplomate_App_Started",
        "custentity_cs_diplomate_cert_start (Row 199)",
        "Not Bringing Over to Zoho - IGNORE | CS Diplomate Started - NO - REMOVE MAPPING",
        "DO NOT DELETE from Zoho CRM! Zoho field is actively mapped from Row 199. Action: In migrator.py, remove the mapping for custentity_cs_ped_ob_diplomate_cert_star."
    ],
    [
        "Customers to Accounts",
        "custentity_cs_ped_ob_tech_cert_expire",
        "Cs Ped Ob Tech Cert Expire (Custom)",
        "CS Techniques Expires",
        "CS_Techniques_Cert_Expires",
        "custentity_cs_technique_expiration (Row 205)",
        "Not Bringing Over to Zoho - IGNORE | CS Techniques Expires - NO - REMOVE MAPPING",
        "DO NOT DELETE from Zoho CRM! Zoho field is actively mapped from Row 205. Action: In migrator.py, remove the mapping for custentity_cs_ped_ob_tech_cert_expire."
    ],
    [
        "Customers to Accounts",
        "custentity_cs_ped_ob_tech_cert_start",
        "Cs Ped Ob Tech Cert Start (Custom)",
        "CS Techniques Started",
        "CS_Techniques_Application_Started",
        "custentity_cs_technique_cert_start (Row 204)",
        "Not Bringing Over to Zoho - IGNORE | CS Techniques Started - NO - REMOVE MAPPING",
        "DO NOT DELETE from Zoho CRM! Zoho field is actively mapped from Row 204. Action: In migrator.py, remove the mapping for custentity_cs_ped_ob_tech_cert_start."
    ],
    [
        "Customers to Accounts",
        "custentity_free_ns1_drawing_entry",
        "Free Ns1 Drawing Entry (Custom)",
        "Free NM1 Drawing Entry",
        "Free_NM1_Drawing_Entry",
        "Obsolete drawing promo entry",
        "Not Bringing Over to Zoho - IGNORE | Free NM1 Drawing Entry - NO - REMOVE MAPPING",
        "Remove mapping in migration script. NetSuite promotional drawing entry is obsolete."
    ],
    [
        "Customers to Accounts",
        "custentity_free_vm1_drawing_entry",
        "Free Vm1 Drawing Entry (Custom)",
        "Free NM1 Drawing Entry",
        "Free_NM1_Drawing_Entry",
        "Obsolete drawing promo entry",
        "Not Bringing Over to Zoho - IGNORE | Free NM1 Drawing Entry - NO - REMOVE MAPPING",
        "Remove mapping in migration script. NetSuite promotional drawing entry is obsolete."
    ],
    [
        "Customers to Accounts",
        "custentitycsm_2009_drawing",
        "Custentitycsm 2009 Drawing",
        "CSM 2009 Drawing",
        "CSM_2009_Drawing",
        "Obsolete drawing promo entry",
        "Not Bringing Over to Zoho - IGNORE | CSM 2009 Drawing - NO - REMOVE MAPPING",
        "Remove mapping in migration script. NetSuite 2009 promotional drawing entry is obsolete."
    ],
    [
        "Customers to Accounts",
        "custentity_2663_email_address_notif",
        "Email Address for Payment Notification (Custom)",
        "Email Address for Payment Notification",
        "Email_Address_for_Payment_Notification",
        "CC Processor / Electronic Bank Transfer",
        "NO - NOT BRINGING OVER this field",
        "Payment processor internal notification. Exclude from customer profile sync."
    ]
]

for row in remove_mapping_data:
    ws1.append(row)

for r in range(2, ws1.max_row + 1):
    for c in range(1, len(headers1) + 1):
        cell = ws1.cell(row=r, column=c)
        cell.font = regular_font
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

# Sheet 2: Technical Confirmation on "Please Confirm" Rows
ws2 = out_wb.create_sheet(title="Please Confirm Analysis")
ws2.views.sheetView[0].showGridLines = True

headers2 = [
    "Module",
    "NetSuite Field ID",
    "NetSuite Field Name",
    "Category / NetSuite Function",
    "Client (Toni Lee) Review / Status",
    "Developer Technical Confirmation",
    "Final Decision & Action",
    "Rationale"
]
ws2.append(headers2)
h2_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
for col in range(1, len(headers2) + 1):
    c = ws2.cell(row=1, column=col)
    c.fill = h2_fill
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

# Sample detailed technical confirmations representing all categories
confirm_analysis_data = [
    # Payment Gateway & EFT Plumbing in Accounts
    [
        "Customers to Accounts",
        "custentity_2663_customer_refund / direct_debit",
        "EFT Payment & Direct Debit Configs",
        "EFT / Banking Gateway Internals",
        "CC Processor - Do we need for Transaction History - IGNORE",
        "CONFIRMED IGNORE",
        "Do NOT Create in Zoho / Exclude from Migration",
        "NetSuite electronic funds transfer internal configuration. Financial transaction history is tracked in Books/Invoices, not as customer profile flags."
    ],
    [
        "Customers to Accounts",
        "custentity_9572_custref_file_format (and 9572 bank subs)",
        "Bank Reference File Formats",
        "ERP Electronic Banking File Config",
        "CC Processor - Do we need for Transaction History - IGNORE",
        "CONFIRMED IGNORE",
        "Do NOT Create in Zoho / Exclude from Migration",
        "Internal bank clearance file batch specifications used only by NetSuite banking engine."
    ],
    [
        "Customers to Accounts",
        "custentity_ca_cert_expire / ca_cert_start",
        "Clinical Acupressure Cert Expire/Start",
        "Obsolete / Discontinued Certification",
        "Not Bringing Over to Zoho - IGNORE",
        "CONFIRMED IGNORE",
        "Do NOT Create in Zoho / Exclude from Migration",
        "Legacy certification track discontinued by IAHE; client explicitly confirmed not bringing over."
    ],
    [
        "Customers to Accounts",
        "custentity_course_available / course_prospect",
        "Course Available & Course Prospect",
        "Website Portal Marketing Tags",
        "Not Bringing Over to Zoho - Zoho to Build - IGNORE",
        "CONFIRMED IGNORE",
        "Do NOT Create in Zoho / Exclude from Migration",
        "NetSuite website catalog prospect cookies. Will be natively tracked in Zoho Marketing Automation / Portal."
    ],
    [
        "Customers to Accounts",
        "custentity_contr_start/end (BI/UI Sat & Sponsor)",
        "Satellite & Sponsor Contract Dates (13 fields)",
        "Partner Affiliation Contracts",
        "In TABLE - 2 Steps - Intl Satellite / Sponsor Type dropdown",
        "CONFIRMED SUBFORM MAPPING",
        "Map to 'International_Affiliates_Sponsors' Subform",
        "Routing repeating contract dates into the existing Subform avoids creating 13 standalone custom fields, preserving field quota."
    ],
    [
        "Customers to Accounts",
        "16 Fields (Alt Name, Certifications, 3rd Party, etc.)",
        "Clinician Profiles & Billing Tags",
        "Core Healthcare Practitioner Attributes",
        "TML Added Field 10.29.26",
        "CONFIRMED & ALREADY LIVE",
        "Already created & mapped in Zoho CRM",
        "Verified live in CRM: Alt_Name, Additional_Certifications, Authored_Articles, rd_Party_Account_No, On_Credit_Hold, etc."
    ],

    # Vendors
    [
        "Vendors Mapping",
        "custentity_industry_city2 / industrybooth1-3",
        "Trade Show Booth & Industry Dates (15+ fields)",
        "Obsolete Annual Conference Data",
        "I DELETED this field in NS - IGNORE",
        "CONFIRMED IGNORE",
        "Do NOT Create in Zoho / Exclude from Migration",
        "Client explicitly deleted these temporary trade show exhibition booth fields directly from NetSuite."
    ],
    [
        "Vendors Mapping",
        "shipaddress1-2, shipcity, shipstate, shipzip, shipcountry",
        "Vendor Shipping Address (6 fields)",
        "Physical Logistics & Supply Distribution",
        "Client Email Request: Needs Shipping Address just like Customer",
        "CONFIRMED & CREATED LIVE",
        "Successfully created in Zoho CRM today",
        "Created Shipping_Street, Shipping_Street_2, Shipping_City, Shipping_State, Shipping_Zip, Shipping_Country on Vendors layout."
    ],

    # Products / Items
    [
        "Items to Products",
        "shoppingdotcomcategory, shopzillacategoryid, yahooproductfeed",
        "Third-Party Shopping Feeds (20+ fields)",
        "Public E-commerce Comparison Feeds",
        "Please Confirm: Create Custom Field in Zoho or Ignore",
        "CONFIRMED IGNORE",
        "Do NOT Create in Zoho / Exclude from Migration",
        "IAHE sells healthcare professional continuing education, manuals, and anatomical models. Yahoo/Shopzilla public feeds are legacyNetSuite e-commerce artifacts with 0 relevance to Zoho CRM."
    ],
    [
        "Items to Products",
        "unbuildvarianceaccount, vendreturnvarianceaccount, wipvarianceacct",
        "Manufacturing & Assembly Variance Accounting (30+ fields)",
        "ERP Cost Accounting Ledgers",
        "Please Confirm: Create Custom Field in Zoho or Ignore",
        "CONFIRMED IGNORE",
        "Do NOT Create in Zoho / Exclude from Migration",
        "These are General Ledger balance-sheet accounting routing accounts handled by Zoho Books / NetSuite GL, not CRM product attributes."
    ],
    [
        "Items to Products",
        "custitem_av_notes, custitem_baby_city, custitem_ae_comp, etc.",
        "Seminar Logistics & Faculty Billing (6 fields)",
        "Clinical Continuing Education Operations",
        "TML added 11.2.26",
        "CONFIRMED & LIVE IN CRM",
        "Created & Mapped in Zoho CRM",
        "Co-managed Finances Complete created today; A/V Notes, Baby City, AE Compensated, Invoiced - Travel Visa already exist in Products."
    ],
    [
        "Items to Products",
        "custitem_contract_start_date / custitem_contract_end_date",
        "Royalty Contract Start & End Dates",
        "Faculty Author Royalty Lifecycle",
        "I changed the name of the field to Royalty Contract Start/End Date",
        "CONFIRMED & RENAMED",
        "Verified Live in Zoho CRM",
        "Fields exist in CRM with exact labels: 'Royalty Contract Start Date' and 'Royalty Contract End Date'."
    ],
    [
        "Items to Products",
        "custitem2 (Educational Services Liaison / ESR)",
        "Educational Services Liaison",
        "Course Coordination Liaison",
        "currently Look-up field in Zoho, but needs to be a text field",
        "CONFIRMED MANUAL CONVERSION NEEDED",
        "Convert from Lookup to Text in Layout Setup",
        "Zoho CRM prevents API-level datatype conversion on Lookup fields. In Setup -> Modules -> Products, delete the ESR Lookup and add a Single Line Text field 'ESR'."
    ]
]

for row in confirm_analysis_data:
    ws2.append(row)

for r in range(2, ws2.max_row + 1):
    for c in range(1, len(headers2) + 1):
        cell = ws2.cell(row=r, column=c)
        cell.font = regular_font
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

# Sheet 3: Complete NetSuite Exclude / Ignore Inventory (455 fields)
ws3 = out_wb.create_sheet(title="NetSuite Exclude Inventory")
ws3.views.sheetView[0].showGridLines = True
headers3 = ["Module", "NetSuite Field ID", "NetSuite Field Name", "Client / Technical Rationale", "Migration Action"]
ws3.append(headers3)
h3_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
for col in range(1, len(headers3) + 1):
    c = ws3.cell(row=1, column=col)
    c.fill = h3_fill
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

# Scan all sheets in V9 for all fields confirmed to ignore
all_ignored = []
modules_scan = [
    ('Accounts', 'Customers to Accounts', 4),
    ('Contacts', 'Contacts Mapping', 3),
    ('Vendors', 'Vendors Mapping', 3),
    ('Products', 'Items to Products', 3)
]

for mod, sname, t_col in modules_scan:
    ws = wb_v9[sname]
    for r in range(5, ws.max_row + 1):
        ns_id = str(ws.cell(row=r, column=1).value or '').strip()
        ns_name = str(ws.cell(row=r, column=2).value or '').strip()
        target = str(ws.cell(row=r, column=t_col).value or '').strip()
        if not ns_id and not ns_name: continue
        
        # Check if ignore or deleted or payment or shop feed
        full_text = f"{ns_id} {ns_name} {target}".lower()
        if any(k in full_text for k in ['not bringing', 'ignore', 'i deleted', 'field not needed', 'cc processor', 'drawing', 'feed', 'varianceacct', 'scrapacct', 'wipacct', 'sitemappriority']):
            # Filter out the 8 remove mapping rows which belong in Sheet 1
            if 'remove mapping' not in full_text:
                all_ignored.append([mod, ns_id, ns_name, target if target else "ERP / Store Engine Plumbing", "EXCLUDE from NetSuite Migration"])

for row in all_ignored:
    ws3.append(row)

for r in range(2, ws3.max_row + 1):
    for c in range(1, len(headers3) + 1):
        cell = ws3.cell(row=r, column=c)
        cell.font = regular_font
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

# Auto-adjust column widths
for sheet in [ws1, ws2, ws3]:
    for col in sheet.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = get_column_letter(col[0].column)
        sheet.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 48)

out_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\NetSuite_Field_Analysis_And_Confirmation_Matrix.xlsx'
out_wb.save(out_path)
print(f"Generated clean confirmation workbook at: {out_path}")

