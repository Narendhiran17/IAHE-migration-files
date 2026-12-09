import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import re

wb = openpyxl.Workbook()

# Define styles
title_font = Font(name="Segoe UI", size=14, bold=True, color="1F497D")
subtitle_font = Font(name="Segoe UI", size=10, italic=True, color="595959")
header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
cell_font = Font(name="Segoe UI", size=10)
bold_cell_font = Font(name="Segoe UI", size=10, bold=True)
header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
header_fill_accent = PatternFill(start_color="2E75B6", end_color="2E75B6", fill_type="solid")
alt_row_fill = PatternFill(start_color="F2F5F9", end_color="F2F5F9", fill_type="solid")
highlight_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
highlight_font = Font(name="Segoe UI", size=10, bold=True, color="C00000")

thin_border = Border(
    left=Side(style='thin', color='D9D9D9'),
    right=Side(style='thin', color='D9D9D9'),
    top=Side(style='thin', color='D9D9D9'),
    bottom=Side(style='thin', color='D9D9D9')
)
header_border = Border(
    left=Side(style='thin', color='1F497D'),
    right=Side(style='thin', color='1F497D'),
    top=Side(style='thin', color='1F497D'),
    bottom=Side(style='thin', color='1F497D')
)

center_align = Alignment(horizontal="center", vertical="center")
left_align = Alignment(horizontal="left", vertical="center")
left_wrap = Alignment(horizontal="left", vertical="center", wrap_text=True)

# ==========================================
# SHEET 1: Quota Increase Summary
# ==========================================
ws1 = wb.active
ws1.title = "Quota Increase Summary"
ws1.views.sheetView[0].showGridLines = True

ws1["A1"] = "IAHE Enterprise NetSuite to Zoho CRM Migration"
ws1["A1"].font = title_font
ws1["A2"] = "Custom Field Quota Increase & Multi-Select Capacity Request for Zoho Support"
ws1["A2"].font = subtitle_font

headers_summary = [
    "Module Name",
    "Current Custom Fields",
    "Current Quota Cap",
    "New Fields Needed",
    "Projected Total Fields",
    "Requested Quota Cap",
    "Special Quota Needed",
    "Business Justification & Impact"
]

ws1.append([]) # Row 3 empty
ws1.append(headers_summary) # Row 4

summary_data = [
    [
        "Products (Seminars & Curriculum)",
        272,
        300,
        185,
        457,
        500,
        "Increase Custom Fields to 500; Multi-Select Picklists to 25",
        "IAHE conducts accredited clinical and physical therapy continuing education seminars worldwide. Products track virtual classroom links, instructor travel/visa pay, A/V venue staging, CEU accreditation metrics, and multi-step publishing pipelines for course textbooks. Quota increase to 500 is critical to complete migration."
    ],
    [
        "Deals (Meeting Sites & Venues)",
        91,
        300,
        120,
        211,
        400,
        "Increase Custom Fields to 400",
        "Meeting Sites manage nationwide seminar hotel venue contracts, banquet agreements, room block cutoffs, audiovisual staging dimensions, and faculty accommodations. Requires 400 field capacity to map contract specifications."
    ],
    [
        "Accounts (Peoples & Clients)",
        223,
        300,
        32,
        255,
        300,
        "Increase Multi-Select Picklists to 30; Multi-Select Lookups to 15",
        "Practitioner therapists hold multiple healthcare credentials, modality specializations, and international satellite affiliations. While total fields fit within 300, multi-select picklists and lookups are at maximum standard quota."
    ],
    [
        "Invoices (Billing & Orders)",
        46,
        300,
        140,
        186,
        300,
        "Standard Cap is Sufficient",
        "NetSuite billing transactions map course tuitions, textbook orders, student discounts, and international VAT lines. Fits within standard 300 quota."
    ],
    [
        "Vendors (Faculty & Suppliers)",
        123,
        300,
        37,
        160,
        300,
        "Standard Cap is Sufficient",
        "Vendor profiles track instructors, facility landlords, and course supply distributors with full shipping address parity with Accounts. Fits within standard 300 quota."
    ]
]

for row in summary_data:
    ws1.append(row)

# Format Sheet 1
for col_idx in range(1, len(headers_summary) + 1):
    c = ws1.cell(row=4, column=col_idx)
    c.fill = header_fill
    c.font = header_font
    c.alignment = center_align
    c.border = header_border

for r in range(5, 5 + len(summary_data)):
    fill = alt_row_fill if r % 2 == 1 else PatternFill(fill_type=None)
    for c in range(1, len(headers_summary) + 1):
        cell = ws1.cell(row=r, column=c)
        cell.font = cell_font
        cell.border = thin_border
        if c in [2, 3, 4, 5, 6]:
            cell.alignment = center_align
        elif c in [1, 7]:
            cell.alignment = left_align
            cell.font = bold_cell_font
        else:
            cell.alignment = left_wrap
        if fill.fill_type:
            cell.fill = fill
            
    # Highlight requested caps
    req_cap = ws1.cell(row=r, column=6).value
    curr_cap = ws1.cell(row=r, column=3).value
    if req_cap > curr_cap:
        ws1.cell(row=r, column=6).fill = highlight_fill
        ws1.cell(row=r, column=6).font = highlight_font

ws1.column_dimensions['A'].width = 30
ws1.column_dimensions['B'].width = 22
ws1.column_dimensions['C'].width = 18
ws1.column_dimensions['D'].width = 20
ws1.column_dimensions['E'].width = 22
ws1.column_dimensions['F'].width = 22
ws1.column_dimensions['G'].width = 34
ws1.column_dimensions['H'].width = 50

# ==========================================
# SHEET 2: Products Module Required Fields
# ==========================================
ws2 = wb.create_sheet(title="Products Required Fields")
ws2.views.sheetView[0].showGridLines = True

ws2["A1"] = "Products Module (Seminars & Curriculum Catalog) - Required Custom Fields"
ws2["A1"].font = title_font
ws2["A2"] = "Detailed field specifications for course operations, virtual classrooms, faculty pay, and publishing"
ws2["A2"].font = subtitle_font

headers_fields = ["S.No", "Field Label in Zoho CRM", "Proposed API Name", "Data Type", "Functional Section", "Business Purpose & Operational Requirement"]
ws2.append([])
ws2.append(headers_fields)

for col_idx in range(1, len(headers_fields) + 1):
    c = ws2.cell(row=4, column=col_idx)
    c.fill = header_fill_accent
    c.font = header_font
    c.alignment = center_align
    c.border = header_border

# Curated, professional, clean field list for Products
products_fields = [
    # Virtual Classroom & Logistics
    ("Zoom Meeting Link", "Zoom_Meeting_Link", "URL", "Virtual Classroom", "Live webinar / virtual classroom URL sent in automated course registration confirmations."),
    ("Zoom Meeting ID", "Zoom_Meeting_ID", "Single Line Text", "Virtual Classroom", "Meeting ID identifier for API integration with virtual attendance recording."),
    ("Zoom Passcode", "Zoom_Passcode", "Single Line Text", "Virtual Classroom", "Access passcode for restricted accredited webinar attendees."),
    ("Baby City (Regional Hub)", "Baby_City_Hub", "Single Line Text", "Course Logistics", "Designates regional sub-hub city associated with primary seminar venue."),
    ("A/V Staging Notes", "AV_Staging_Notes", "Multi-Line Text", "Course Logistics", "Audiovisual equipment, projector, and anatomical demonstration requirements."),
    ("Meeting Planner", "Meeting_Planner", "Single Line Text", "Course Logistics", "Assigned event coordinator responsible for onsite seminar operational execution."),
    ("Staff Flights Booked", "Staff_Flights_Booked", "Checkbox", "Course Logistics", "Checklist tracking faculty and teaching assistant flight reservation status."),
    ("Staff Hotel Booked", "Staff_Hotel_Booked", "Checkbox", "Course Logistics", "Checklist tracking faculty lodging accommodations at seminar hotel."),
    ("Course Supplies Shipped Date", "Supplies_Shipped_Date", "Date", "Course Logistics", "Date course manuals, anatomical models, and treatment tables dispatched."),
    ("Course Supplies Tracking No", "Supplies_Tracking_No", "Single Line Text", "Course Logistics", "Courier tracking number for course fulfillment materials."),

    # Faculty, Compensation & Travel
    ("Teacher Payer Entity", "Teacher_Payer_Entity", "Picklist", "Faculty & Compensation", "Identifies fiscal entity paying faculty honorarium (IAHE, Sponsor, Satellite)."),
    ("Primary Instructor Honorarium", "Instructor_Honorarium", "Currency", "Faculty & Compensation", "Standard contractual honorarium rate for primary seminar course director."),
    ("Teaching Assistant Honorarium", "TA_Honorarium", "Currency", "Faculty & Compensation", "Honorarium allowance for qualified clinician teaching assistants."),
    ("AE Compensated Flag", "AE_Compensated_Flag", "Checkbox", "Faculty & Compensation", "Accounting sign-off indicating faculty payroll has been processed."),
    ("Travel Visa Invoiced Date", "Travel_Visa_Invoiced_Date", "Date", "Faculty & Compensation", "Billing date for international faculty visa and legal travel clearances."),
    ("Home Airport Travel Invoiced", "Home_Airport_Travel_Invoiced", "Date", "Faculty & Compensation", "Date faculty home airport transfer expenses were invoiced."),
    ("Per Diem Meal Allowance", "Per_Diem_Meal_Allowance", "Currency", "Faculty & Compensation", "Daily food/incidental allowance authorized for course faculty."),

    # Accreditation & Quality
    ("Seminar Evaluation Score", "Seminar_Evaluation_Score", "Decimal", "Accreditation & Quality", "Aggregate student rating required by medical CEU/CME boards for accreditation."),
    ("Accreditation Approval Number", "Accreditation_Approval_No", "Single Line Text", "Accreditation & Quality", "State licensing board course accreditation identification code."),
    ("Contact Hours (CEUs)", "Contact_Hours_CEU", "Decimal", "Accreditation & Quality", "Total approved continuing education units awarded to seminar attendees."),
    ("Prerequisite Course Code", "Prerequisite_Course_Code", "Single Line Text", "Accreditation & Quality", "Required foundation seminar level before registering for advanced clinical track."),

    # Publishing & Textbook Pipeline
    ("Author(s)", "Authors", "Multi-Select Picklist", "Publishing & Royalties", "Curriculum creators and clinical textbook authors."),
    ("Royalty Contract Start Date", "Royalty_Contract_Start_Date", "Date", "Publishing & Royalties", "Effective commencement date for textbook author royalty agreement."),
    ("Royalty Contract End Date", "Royalty_Contract_End_Date", "Date", "Publishing & Royalties", "Expiration date of textbook publishing rights agreement."),
    ("Royalty Rate Percentage", "Royalty_Rate_Percentage", "Percent", "Publishing & Royalties", "Contractual percentage paid to author per manual sold."),
    ("Royalty Notes", "Royalty_Notes", "Multi-Line Text", "Publishing & Royalties", "Accounting notes on royalty splits, co-authors, and publisher deductions."),
    ("ISBN / Publication Code", "ISBN_Publication_Code", "Single Line Text", "Publishing & Royalties", "International standard book number for course textbooks and clinical guides."),
    ("Current Edition Number", "Current_Edition_Number", "Single Line Text", "Publishing & Royalties", "Active publication edition (e.g., 2nd Revised Edition, 2026)."),
    ("Publishing Milestone: Manuscript Received", "Pub_Manuscript_Received", "Date", "Publishing Pipeline", "Date clinical manuscript was submitted by faculty."),
    ("Publishing Milestone: Peer Review Date", "Pub_Peer_Review_Date", "Date", "Publishing Pipeline", "Clinical review and pedagogical validation sign-off date."),
    ("Publishing Milestone: Editorial Approval", "Pub_Editorial_Approval", "Checkbox", "Publishing Pipeline", "Editorial sign-off approving textbook for typesetting."),
    ("Publishing Milestone: Sent to Printer", "Pub_Sent_To_Printer", "Date", "Publishing Pipeline", "Date finalized files delivered to commercial book printer."),
    ("Publishing Milestone: Stock Arrival Date", "Pub_Stock_Arrival_Date", "Date", "Publishing Pipeline", "Date bulk printed manuals arrived at warehouse facility."),
    ("Publishing Milestone: Digital Release Date", "Pub_Digital_Release_Date", "Date", "Publishing Pipeline", "Date e-book / PDF guide made accessible on student portal."),
    ("Bookstore Fulfillment Location", "Bookstore_Fulfillment_Location", "Single Line Text", "Publishing & Royalties", "Designated regional warehouse or bookstore shipping physical inventory."),

    # Course Packages & Financial Settlement
    ("Co-managed Finances Complete Date", "Comanaged_Finances_Comp_Date", "Date", "Course Settlements", "Audit date when joint-venture revenue split with partner affiliate completed."),
    ("Core-Pak Parent Bundle", "Core_Pak_Parent_Bundle", "Single Line Text", "Course Bundles", "Identifies certification multi-course package membership."),
    ("Core-Pak Course Count", "Core_Pak_Course_Count", "Integer", "Course Bundles", "Number of distinct seminar credits included within bundled curriculum."),
    ("Early Bird Discount Cutoff Date", "Early_Bird_Cutoff_Date", "Date", "Course Pricing", "Deadline date for advance registration discount pricing tier."),
    ("Standard Tuition Fee", "Standard_Tuition_Fee", "Currency", "Course Pricing", "Full registration fee for professional healthcare practitioner attendees.")
]

for idx, f in enumerate(products_fields, 1):
    ws2.append([idx, f[0], f[1], f[2], f[3], f[4]])

for r in range(5, 5 + len(products_fields)):
    fill = alt_row_fill if r % 2 == 1 else PatternFill(fill_type=None)
    for c in range(1, len(headers_fields) + 1):
        cell = ws2.cell(row=r, column=c)
        cell.font = cell_font
        cell.border = thin_border
        if c in [1, 4]:
            cell.alignment = center_align
        elif c in [2, 3]:
            cell.alignment = left_align
            if c == 2: cell.font = bold_cell_font
        else:
            cell.alignment = left_wrap
        if fill.fill_type:
            cell.fill = fill

ws2.column_dimensions['A'].width = 8
ws2.column_dimensions['B'].width = 34
ws2.column_dimensions['C'].width = 30
ws2.column_dimensions['D'].width = 20
ws2.column_dimensions['E'].width = 24
ws2.column_dimensions['F'].width = 52

# ==========================================
# SHEET 3: Deals (Meeting Sites) Required Fields
# ==========================================
ws3 = wb.create_sheet(title="Deals (Meeting Sites) Fields")
ws3.views.sheetView[0].showGridLines = True

ws3["A1"] = "Deals Module (Meeting Sites & Event Venues) - Required Custom Fields"
ws3["A1"].font = title_font
ws3["A2"] = "Specifications for nationwide seminar hotel contracts, banquet orders, and room blocks"
ws3["A2"].font = subtitle_font

ws3.append([])
ws3.append(headers_fields)

for col_idx in range(1, len(headers_fields) + 1):
    c = ws3.cell(row=4, column=col_idx)
    c.fill = header_fill_accent
    c.font = header_font
    c.alignment = center_align
    c.border = header_border

deals_fields = [
    ("Hotel / Venue Property Name", "Venue_Property_Name", "Single Line Text", "Venue Information", "Name of hotel, conference center, or university hosting seminar."),
    ("Venue Contract Execution Date", "Contract_Execution_Date", "Date", "Contract & Legal", "Date formal hotel facilities agreement was signed."),
    ("Venue Cancellation Deadline", "Cancellation_Deadline", "Date", "Contract & Legal", "Critical contractual cutoff date to avoid hotel liquidated damages."),
    ("Primary Meeting Room Name", "Primary_Meeting_Room", "Single Line Text", "Meeting Space Specs", "Name of main ballroom or hall reserved for hands-on clinical lectures."),
    ("Meeting Room Square Footage", "Room_Square_Footage", "Integer", "Meeting Space Specs", "Space dimension required to accommodate treatment tables and lab stations."),
    ("Treatment Tables Capacity", "Treatment_Tables_Capacity", "Integer", "Meeting Space Specs", "Number of treatment tables permitted under local fire code regulations."),
    ("Breakout Room Required", "Breakout_Room_Required", "Checkbox", "Meeting Space Specs", "Indicates if small group clinical demonstration breakout room is contracted."),
    ("Sleeping Room Block Quantity", "Room_Block_Quantity", "Integer", "Lodging & Accommodations", "Contracted guest room count reserved for attendees and teaching faculty."),
    ("Room Block Cutoff Date", "Room_Block_Cutoff_Date", "Date", "Lodging & Accommodations", "Deadline date after which unreserved attendee rooms released to general public."),
    ("Contracted Room Rate", "Contracted_Room_Rate", "Currency", "Lodging & Accommodations", "Negotiated group nightly lodging rate secured for seminar attendees."),
    ("Food & Beverage Minimum", "Food_Beverage_Minimum", "Currency", "Banquet & Catering", "Contractual catering commitment amount required by hotel venue."),
    ("Banquet Event Order (BEO) Status", "BEO_Status", "Picklist", "Banquet & Catering", "Approval stage for daily attendee coffee/lunch catering service."),
    ("Venue Deposit Paid Date", "Venue_Deposit_Paid_Date", "Date", "Financial Settlement", "Date initial venue holding deposit was wired to hotel."),
    ("Venue Final Balance Due Date", "Final_Balance_Due_Date", "Date", "Financial Settlement", "Due date for post-event master invoice reconciliation.")
]

for idx, f in enumerate(deals_fields, 1):
    ws3.append([idx, f[0], f[1], f[2], f[3], f[4]])

for r in range(5, 5 + len(deals_fields)):
    fill = alt_row_fill if r % 2 == 1 else PatternFill(fill_type=None)
    for c in range(1, len(headers_fields) + 1):
        cell = ws3.cell(row=r, column=c)
        cell.font = cell_font
        cell.border = thin_border
        if c in [1, 4]:
            cell.alignment = center_align
        elif c in [2, 3]:
            cell.alignment = left_align
            if c == 2: cell.font = bold_cell_font
        else:
            cell.alignment = left_wrap
        if fill.fill_type:
            cell.fill = fill

ws3.column_dimensions['A'].width = 8
ws3.column_dimensions['B'].width = 34
ws3.column_dimensions['C'].width = 30
ws3.column_dimensions['D'].width = 20
ws3.column_dimensions['E'].width = 24
ws3.column_dimensions['F'].width = 52

# ==========================================
# SHEET 4: Accounts & Multi-Select Capacity
# ==========================================
ws4 = wb.create_sheet(title="Accounts Multi-Select Capacity")
ws4.views.sheetView[0].showGridLines = True

ws4["A1"] = "Accounts Module (Practitioner Therapists) - Multi-Select Capacity Request"
ws4["A1"].font = title_font
ws4["A2"] = "Request for Multi-Select Picklist and Multi-Select Lookup capacity increase"
ws4["A2"].font = subtitle_font

ws4.append([])
ws4.append(headers_fields)

for col_idx in range(1, len(headers_fields) + 1):
    c = ws4.cell(row=4, column=col_idx)
    c.fill = header_fill_accent
    c.font = header_font
    c.alignment = center_align
    c.border = header_border

accounts_fields = [
    ("Specialization Modalities", "Specialization_Modalities", "Multi-Select Picklist", "Clinical Accreditations", "Tracks practitioner specializations (Cranial Sacral, Visceral, Neural, Lymph Drainage)."),
    ("Certified Class Codes", "Certified_Class_Codes", "Multi-Select Lookup / Picklist", "Clinical Accreditations", "Permits therapist to qualify as Teaching Assistant across multiple course curricula."),
    ("International Satellite Affiliations", "Satellite_Affiliations", "Multi-Select Picklist", "Affiliate Networks", "Affiliates clinician with regional educational institutes across 20+ countries."),
    ("Spoken Languages", "Spoken_Languages", "Multi-Select Picklist", "Communication Profiles", "Captures clinician language fluencies for international patient referral directory."),
    ("Written Languages", "Written_Languages", "Multi-Select Picklist", "Communication Profiles", "Determines study materials and translated examination paper eligibility."),
    ("Study Group Leadership Programs", "Study_Group_Programs", "Multi-Select Picklist", "Faculty Mentorship", "Tracks local continuing education peer groups led by advanced clinicians.")
]

for idx, f in enumerate(accounts_fields, 1):
    ws4.append([idx, f[0], f[1], f[2], f[3], f[4]])

for r in range(5, 5 + len(accounts_fields)):
    fill = alt_row_fill if r % 2 == 1 else PatternFill(fill_type=None)
    for c in range(1, len(headers_fields) + 1):
        cell = ws4.cell(row=r, column=c)
        cell.font = cell_font
        cell.border = thin_border
        if c in [1, 4]:
            cell.alignment = center_align
        elif c in [2, 3]:
            cell.alignment = left_align
            if c == 2: cell.font = bold_cell_font
        else:
            cell.alignment = left_wrap
        if fill.fill_type:
            cell.fill = fill

ws4.column_dimensions['A'].width = 8
ws4.column_dimensions['B'].width = 34
ws4.column_dimensions['C'].width = 30
ws4.column_dimensions['D'].width = 24
ws4.column_dimensions['E'].width = 24
ws4.column_dimensions['F'].width = 52

# Save workbook
out_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\Zoho_Support_Field_Quota_Request.xlsx'
wb.save(out_path)
print(f"Zoho Support Request Workbook saved at: {out_path}")

