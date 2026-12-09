import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

wb = openpyxl.Workbook()

# Sheet 1: Module Limit Increase Summary
ws1 = wb.active
ws1.title = "Quota Increase Summary"
ws1.views.sheetView[0].showGridLines = True

# Styling definitions
header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
title_font = Font(name="Calibri", size=14, bold=True, color="1F497D")
subtitle_font = Font(name="Calibri", size=10, italic=True, color="595959")
bold_font = Font(name="Calibri", size=11, bold=True)
regular_font = Font(name="Calibri", size=11)
center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
left_align = Alignment(horizontal="left", vertical="center", wrap_text=True)
thin_border = Border(
    left=Side(style='thin', color='D9D9D9'),
    right=Side(style='thin', color='D9D9D9'),
    top=Side(style='thin', color='D9D9D9'),
    bottom=Side(style='thin', color='D9D9D9')
)
header_border = Border(
    left=Side(style='medium', color='1F497D'),
    right=Side(style='medium', color='1F497D'),
    top=Side(style='medium', color='1F497D'),
    bottom=Side(style='medium', color='1F497D')
)
row_alt_fill = PatternFill(start_color="F2F5F9", end_color="F2F5F9", fill_type="solid")

# Title Block - Sheet 1
ws1["A1"] = "IAHE Enterprise NetSuite to Zoho CRM Migration"
ws1["A1"].font = title_font
ws1["A2"] = "Request for Custom Field, Multi-Select Picklist & Lookup Limit Adjustments"
ws1["A2"].font = subtitle_font

headers_summary = [
    "Module Name",
    "Current Custom Fields Used",
    "Current Limit / Cap",
    "New Fields Required",
    "Proposed New Quota",
    "Specific Constraints Faced",
    "Business Justification & Impact"
]

ws1.append([]) # Row 3 empty
ws1.append(headers_summary) # Row 4

summary_data = [
    [
        "Products (Seminars & Curriculum)",
        "270 Custom Fields (285 Total)",
        "300 Custom Fields",
        "21 Fields",
        "350 Custom Fields",
        "Overall custom field ceiling (270/300 used) prevents adding curriculum, A/V logistics, publishing pipeline, and seminar scoring fields. Multi-Select Lookup limits also reached.",
        "IAHE conducts clinical and manual therapy seminars globally. NetSuite tracks 50+ pedagogical and operational attributes per seminar (Zoom links, teacher compensation, publishing milestones, audio-visual specs). Hitting the 300-field limit halts academic course catalog migration."
    ],
    [
        "Vendors",
        "116 Custom Fields (126 Total)",
        "Standard Vendor Layout limits",
        "10 Fields",
        "150 Custom Fields",
        "Zoho CRM Vendor module natively lacks standard Shipping Address fields. Also requires vendor classification and transaction delivery preference fields to match Customer layout.",
        "IAHE vendors frequently act as partner institutes, seminar hosts, and supply distributors requiring two-way synchronization with Accounts/Customers (including identical Shipping and Billing profiles). Full address parity is required to support NetSuite AP/AR operations."
    ],
    [
        "Accounts (Peoples & Organizations)",
        "223 Custom Fields (239 Total)",
        "17 Multi-Select Picklists, 7 Multi-Select Lookups",
        "Quota buffer for Multi-Select Lookups & Picklists",
        "Increase Multi-Select Picklist limit to 30; Multi-Select Lookups to 15",
        "Exhausted multi-select lookup and picklist quotas. While recurring subforms have absorbed affiliate dates, multi-association tags (Class Codes, Modalities, Specializations) require capacity.",
        "Therapist practitioners hold multiple accreditations, certifications, modalities, and satellite affiliations. Without multi-select capability, practitioners cannot be properly segmented for continuing education credit verification and compliance reporting."
    ],
    [
        "Contacts",
        "54 Custom Fields (76 Total)",
        "Standard Edition Limits",
        "Quota buffer for future expansion",
        "100 Custom Fields",
        "Need flexibility to map direct therapist contact methods and secondary professional roles without layout lockouts.",
        "Ensures seamless contact point associations between educational attendees, seminar coordinators, and clinic directors."
    ]
]

for row_idx, row in enumerate(summary_data, start=5):
    ws1.append(row)

# Format Sheet 1
for col_num in range(1, len(headers_summary) + 1):
    cell = ws1.cell(row=4, column=col_num)
    cell.fill = header_fill
    cell.font = header_font
    cell.alignment = center_align
    cell.border = header_border

for row in range(5, 5 + len(summary_data)):
    fill = row_alt_fill if row % 2 == 1 else PatternFill(fill_type=None)
    for col in range(1, len(headers_summary) + 1):
        c = ws1.cell(row=row, column=col)
        c.font = regular_font
        c.border = thin_border
        if col in [2, 3, 4, 5]:
            c.alignment = center_align
        else:
            c.alignment = left_align
        if fill.fill_type:
            c.fill = fill

ws1.column_dimensions['A'].width = 30
ws1.column_dimensions['B'].width = 24
ws1.column_dimensions['C'].width = 22
ws1.column_dimensions['D'].width = 20
ws1.column_dimensions['E'].width = 24
ws1.column_dimensions['F'].width = 36
ws1.column_dimensions['G'].width = 46


# Sheet 2: Field Specification
ws2 = wb.create_sheet(title="Field Specifications")
ws2.views.sheetView[0].showGridLines = True

ws2["A1"] = "Detailed Field Requirement & Business Use Cases"
ws2["A1"].font = title_font
ws2["A2"] = "Complete list of custom fields to be provisioned across Zoho CRM modules for IAHE NetSuite Migration"
ws2["A2"].font = subtitle_font

headers_fields = [
    "Module",
    "NetSuite Field ID / Origin",
    "Proposed Field Label in Zoho CRM",
    "Proposed API Name",
    "Data Type",
    "Picklist Values / Relationships",
    "Target Section / Layout Block",
    "Detailed Business Use Case & Requirement Rationale"
]

ws2.append([]) # Row 3 empty
ws2.append(headers_fields) # Row 4

fields_data = [
    # Vendors Module (10 Fields)
    [
        "Vendors",
        "shipaddress1",
        "Shipping Street",
        "Shipping_Street",
        "Single Line",
        "N/A",
        "Shipping Address Information",
        "Primary street address for vendor shipments, teaching collateral, and seminar kit deliveries. Required for full parity with Customer Shipping Address."
    ],
    [
        "Vendors",
        "shipaddress2",
        "Shipping Street 2",
        "Shipping_Street_2",
        "Single Line",
        "N/A",
        "Shipping Address Information",
        "Suite, unit, building, or secondary address detail for shipping supplies and physical course materials to vendors/distributors."
    ],
    [
        "Vendors",
        "shipcity",
        "Shipping City",
        "Shipping_City",
        "Single Line",
        "N/A",
        "Shipping Address Information",
        "City for vendor physical distribution. Directly synced with Customer module shipping city via two-way automation."
    ],
    [
        "Vendors",
        "shipstate",
        "Shipping State/Province",
        "Shipping_State",
        "Single Line",
        "N/A",
        "Shipping Address Information",
        "State or Province for shipping logistics, tax assessment, and automated location routing."
    ],
    [
        "Vendors",
        "shipzip",
        "Shipping Zip/Postal Code",
        "Shipping_Zip",
        "Single Line",
        "N/A",
        "Shipping Address Information",
        "Postal code for shipping rate calculations, delivery tracking, and courier address validation."
    ],
    [
        "Vendors",
        "shipcountry",
        "Shipping Country",
        "Shipping_Country",
        "Single Line",
        "N/A",
        "Shipping Address Information",
        "Country code/name for international suppliers, satellite branches, and course textbook consignees."
    ],
    [
        "Vendors",
        "custentity_association",
        "Association",
        "Association",
        "Multi-Select Picklist",
        "IAHE, BI, UI, VM, CSI, ND, CS, CSD, NM, OSTEOPATHIC",
        "Vendor Classification",
        "Identifies professional alliance or educational affiliate body associated with the vendor. Shared identical schema with Customers/Peoples module."
    ],
    [
        "Vendors",
        "custentity_send_trans_via",
        "Send Transactions Via",
        "Send_Transactions_Via",
        "Picklist",
        "Email, Mail, Fax, Portal",
        "Communication & Billing Preferences",
        "Preferred method for transmitting vendor purchase orders, remittance notices, and royalty settlement vouchers."
    ],
    [
        "Vendors",
        "custentity_vendor_type",
        "Vendor Type",
        "Vendor_Type",
        "Picklist",
        "Instructor, Distributor, Facility/Venue, A/V Vendor, Author, General Supplier",
        "Vendor Classification",
        "Categorizes vendor type for accounts payable automation, contractual tax compliance (e.g. 1099 vs corporate), and role-based filtering."
    ],
    [
        "Vendors",
        "custentity_print_on_check_as",
        "Print on Check As",
        "Print_on_Check_As",
        "Single Line",
        "N/A",
        "Financial & Payment Information",
        "Legal entity or payee name required for check disbursements and banking transactions, when different from DBA/Company name."
    ],

    # Products Module (21 Fields)
    [
        "Products",
        "custitem_zoom_link",
        "Zoom Link",
        "Zoom_Link",
        "URL / Single Line",
        "N/A",
        "Virtual Seminar Information",
        "Live classroom URL for virtual and hybrid healthcare continuing education seminars, transmitted automatically in student enrollment notifications."
    ],
    [
        "Products",
        "custitem_teacher_payer",
        "Teacher Payer",
        "Teacher_Payer",
        "Picklist",
        "IAHE, Local Sponsor, Co-Sponsor, Satellite Entity",
        "Seminar Administration & Faculty",
        "Identifies the fiscal entity responsible for instructor honorariums, travel reimbursements, and faculty lodging."
    ],
    [
        "Products",
        "custitem_author",
        "Author(s)",
        "Authors",
        "Multi-Select Picklist / Lookup",
        "Dynamic (Faculty & Clinician Roster)",
        "Academic & Publication Details",
        "Captures curriculum creators, book authors, and clinical researchers associated with course manuals, educational kits, and literature."
    ],
    [
        "Products",
        "custitem_av_notes",
        "A/V Notes",
        "AV_Notes",
        "Multi-Line Text",
        "N/A",
        "Event Logistics & Venue Specs",
        "Technical audiovisual, anatomical model, and demonstration requirements (projectors, treatment tables, biomechanical rigs) for seminar operations."
    ],
    [
        "Products",
        "custitem_travel_visa_inv_date",
        "Travel Visa Invoiced Date",
        "Travel_Visa_Invoiced_Date",
        "Date",
        "N/A",
        "Faculty Logistics & Compliance",
        "Tracks invoice date for international instructor travel visas, work permits, and cross-border clinical teaching compliance."
    ],
    [
        "Products",
        "custitem_ae_compensated",
        "AE Compensated",
        "AE_Compensated",
        "Checkbox",
        "True / False",
        "Faculty & Financial Tracking",
        "Indicates whether the primary instructor / Account Executive compensation has been finalized and processed for the seminar."
    ],
    [
        "Products",
        "custitem_baby_city",
        "Baby City",
        "Baby_City",
        "Single Line",
        "N/A",
        "Seminar Logistics & Demographics",
        "NetSuite operational marker indicating satellite or regional sub-hub associated with a primary metropolitan course location."
    ],
    [
        "Products",
        "custitem_comanaged_finances_comp_date",
        "Co-managed Event Finances Comp Date",
        "Comanaged_Finances_Comp_Date",
        "Date",
        "N/A",
        "Financial & Settlement Tracking",
        "Audit date when financial reconciliation and profit-sharing between IAHE and co-managing partner organizations was completed."
    ],
    [
        "Products",
        "custitem_seminar_eval_score",
        "Seminar Eval Score",
        "Seminar_Eval_Score",
        "Decimal / Percent",
        "N/A",
        "Curriculum Quality & Accreditation",
        "Cumulative student evaluation score required by healthcare accreditation boards (CEU/CME) to maintain course certification standards."
    ],
    [
        "Products",
        "custitem_royalty_due_notes",
        "Royalty Due Notes",
        "Royalty_Due_Notes",
        "Multi-Line Text",
        "N/A",
        "Academic Publishing & Royalties",
        "Contractual notes detailing royalties owed to instructors, authors, or developer estates for proprietary course manuals and DVD/digital assets."
    ],
    [
        "Products",
        "custitem_publishing_notes",
        "Publishing Notes",
        "Publishing_Notes",
        "Multi-Line Text",
        "N/A",
        "Academic Publishing & Royalties",
        "Editorial revision logs, printing batch details, and publisher notes for academic manuals and anatomical study guides."
    ],
    [
        "Products",
        "custitem_pub_draft_received",
        "Pub Milestone: Draft Received",
        "Pub_Draft_Received",
        "Date",
        "N/A",
        "Publishing Pipeline Milestones",
        "Tracks date the initial manuscript or curriculum draft was received from author/faculty."
    ],
    [
        "Products",
        "custitem_pub_peer_review_date",
        "Pub Milestone: Peer Review Date",
        "Pub_Peer_Review_Date",
        "Date",
        "N/A",
        "Publishing Pipeline Milestones",
        "Clinical and pedagogical peer-review completion milestone date."
    ],
    [
        "Products",
        "custitem_pub_editorial_approval",
        "Pub Milestone: Editorial Approval",
        "Pub_Editorial_Approval",
        "Checkbox",
        "True / False",
        "Publishing Pipeline Milestones",
        "Sign-off flag by IAHE editorial board approving curriculum text for typesetting and publishing."
    ],
    [
        "Products",
        "custitem_pub_typesetting_date",
        "Pub Milestone: Typesetting Date",
        "Pub_Typesetting_Date",
        "Date",
        "N/A",
        "Publishing Pipeline Milestones",
        "Milestone tracking for layout typesetting, graphic plate insertions, and anatomical diagram formatting."
    ],
    [
        "Products",
        "custitem_pub_isbn",
        "ISBN / Publication Code",
        "ISBN_Publication_Code",
        "Single Line",
        "N/A",
        "Academic Publishing & Royalties",
        "International Standard Book Number or proprietary publication registration code for educational materials."
    ],
    [
        "Products",
        "custitem_pub_edition",
        "Edition Number",
        "Edition_Number",
        "Single Line",
        "N/A",
        "Academic Publishing & Royalties",
        "Tracks current publication edition (e.g. 1st Edition, 2nd Revised Edition) for student syllabus matching."
    ],
    [
        "Products",
        "custitem_pub_printer_sent_date",
        "Pub Milestone: Sent to Printer Date",
        "Pub_Printer_Sent_Date",
        "Date",
        "N/A",
        "Publishing Pipeline Milestones",
        "Date the finalized manual was sent to commercial press for physical publishing run."
    ],
    [
        "Products",
        "custitem_pub_stock_arrival_date",
        "Pub Milestone: Stock Arrival Date",
        "Pub_Stock_Arrival_Date",
        "Date",
        "N/A",
        "Publishing Pipeline Milestones",
        "Date bulk printed manuals arrived at warehouse for seminar fulfillment and inventory registration."
    ],
    [
        "Products",
        "custitem_pub_digital_release_date",
        "Pub Milestone: Digital Release Date",
        "Pub_Digital_Release_Date",
        "Date",
        "N/A",
        "Publishing Pipeline Milestones",
        "Release date for digital e-book / PDF course guides in the student portal."
    ],
    [
        "Products",
        "custitem_pub_rights_status",
        "Publishing Rights Status",
        "Pub_Rights_Status",
        "Picklist",
        "Exclusive IAHE, Co-Owned, Public Domain, Licensed, Pending Renewal",
        "Academic Publishing & Royalties",
        "Legal copyright and distribution rights governance status for intellectual property."
    ]
]

for row in fields_data:
    ws2.append(row)

# Format Sheet 2
for col_num in range(1, len(headers_fields) + 1):
    cell = ws2.cell(row=4, column=col_num)
    cell.fill = header_fill
    cell.font = header_font
    cell.alignment = center_align
    cell.border = header_border

for row in range(5, 5 + len(fields_data)):
    fill = row_alt_fill if row % 2 == 1 else PatternFill(fill_type=None)
    for col in range(1, len(headers_fields) + 1):
        c = ws2.cell(row=row, column=col)
        c.font = regular_font
        c.border = thin_border
        if col in [1, 4, 5]:
            c.alignment = center_align
        else:
            c.alignment = left_align
        if fill.fill_type:
            c.fill = fill

ws2.column_dimensions['A'].width = 16
ws2.column_dimensions['B'].width = 28
ws2.column_dimensions['C'].width = 28
ws2.column_dimensions['D'].width = 26
ws2.column_dimensions['E'].width = 18
ws2.column_dimensions['F'].width = 26
ws2.column_dimensions['G'].width = 28
ws2.column_dimensions['H'].width = 46

out_path = r"C:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\Zoho_CRM_Custom_Field_Increase_Request.xlsx"
wb.save(out_path)
print(f"File successfully generated at: {out_path}")

