"""
Appends and integrates comprehensive mappings for all remaining CRM child/academic modules
into NetSuite_to_ZohoCRM_Field_Mapping_Matrix_v001.xlsx WITHOUT modifying existing sheets.

Modules added:
1. 'Addresses (Subform)'         -> customerAddressbookEntityAddress -> Address_information
2. 'Licenses (Subform)'          -> CUSTOMRECORD_GS_LICENSE_INFORMATION -> License_Information
3. 'Certifications (Subform)'    -> CUSTOMRECORD_CERTIFICATION_CHECKLIST -> Certification_Checklist
4. 'Classes Taken (Subform)'     -> transactionline / Class Registrations -> Classes_Taken
5. 'Future Class Reg (Subform)'  -> transactionline / Class Registrations -> Future_Class_Registration
6. 'Class Codes (Catalog)'       -> classification / CUSTOMLIST_CLASS_TITLE -> Class_Codes
7. 'Curriculum Master'           -> classification / CUSTOMLIST_CLASS_CATEGORY_LIST -> Curriculum_Master
8. 'Intl Affiliates (Subform)'   -> MAP_customer_custentity_satellite_affiliation -> International_Affiliates_Sponsors
"""
import sys, os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

EXCEL_PATH = r"C:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\NetSuite_to_ZohoCRM_Field_Mapping_Matrix_v001.xlsx"

wb = openpyxl.load_workbook(EXCEL_PATH)
existing_sheets = wb.sheetnames
print("Existing sheets before update:", existing_sheets)

# Styling Constants
NAVY_HEADER = "1B365D"
STEEL_BLUE = "4A777A"
WHITE = "FFFFFF"
BORDER_GRAY = "CCCCCC"
LIGHT_GREEN = "E8F5E9"
ACCENT_GREEN = "2E7D32"

thin_border = Border(
    left=Side(style='thin', color=BORDER_GRAY),
    right=Side(style='thin', color=BORDER_GRAY),
    top=Side(style='thin', color=BORDER_GRAY),
    bottom=Side(style='thin', color=BORDER_GRAY)
)

def add_mapping_sheet(title, subtitle, table_header, rows_data):
    if title in wb.sheetnames:
        print(f"Sheet '{title}' already exists. Skipping overwrite.")
        return
    
    ws = wb.create_sheet(title=title)
    ws.views.sheetView[0].showGridLines = True

    # Title Banner
    ws.merge_cells("A1:G1")
    ws["A1"] = title.upper() + " - NETSUITE TO ZOHO CRM FIELD MAPPING"
    ws["A1"].font = Font(name="Segoe UI", size=13, bold=True, color=WHITE)
    ws["A1"].fill = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type="solid")
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 32

    # Subtitle
    ws.merge_cells("A2:G2")
    ws["A2"] = subtitle
    ws["A2"].font = Font(name="Segoe UI", size=9, italic=True, color="555555")
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    # Header Row
    ws.row_dimensions[4].height = 26
    for c_idx, (col_letter, text, width) in enumerate(table_header, 1):
        c = ws[f"{col_letter}4"]
        c.value = text
        c.font = Font(name="Segoe UI", size=10, bold=True, color=WHITE)
        c.fill = PatternFill(start_color=STEEL_BLUE, end_color=STEEL_BLUE, fill_type="solid")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[col_letter].width = width

    # Data Rows
    for r_idx, row in enumerate(rows_data, 5):
        ws.row_dimensions[r_idx].height = 22
        for c_idx, val in enumerate(row, 1):
            c = ws.cell(row=r_idx, column=c_idx, value=val)
            c.font = Font(name="Segoe UI", size=9)
            c.border = thin_border
            c.alignment = Alignment(vertical="center")
            if c_idx == 6: # Status
                c.font = Font(name="Segoe UI", size=9, bold=True, color=ACCENT_GREEN)
                c.fill = PatternFill(start_color=LIGHT_GREEN, end_color=LIGHT_GREEN, fill_type="solid")
                c.alignment = Alignment(horizontal="center", vertical="center")

    print(f"[OK] Added sheet '{title}' with {len(rows_data)} mapped fields.")

STANDARD_HEADERS = [
    ("A", "NetSuite Field / Column ID", 28),
    ("B", "NetSuite Field Name / Label", 30),
    ("C", "Zoho Target Field Label", 28),
    ("D", "Zoho CRM API Name", 26),
    ("E", "Data Type", 16),
    ("F", "Mapping Status", 22),
    ("G", "Implementation & Business Logic", 45)
]

# 1. Addresses (Subform)
address_rows = [
    ("nkey", "Address Internal Key", "Address Key", "Address_Key", "Text", "Mapped", "Unique identifier for address revision"),
    ("defaultbilling", "Default Billing Address", "Default Billing", "Default_Billing", "Boolean", "Mapped", "Flags whether address is primary billing"),
    ("defaultshipping", "Default Shipping Address", "Default Shipping", "Default_Shipping", "Boolean", "Mapped", "Flags whether address is primary shipping"),
    ("label", "Address Label", "Address Label", "Address_Label", "Text", "Mapped", "Custom label e.g., 'Primary Clinic', 'Home'"),
    ("addr1", "Address 1", "Address 1", "Address_1", "Text", "Mapped", "Primary street address"),
    ("addr2", "Address 2", "Address 2", "Address_2", "Text", "Mapped", "Suite, Building, Apt number"),
    ("city", "City", "City", "City", "Text", "Mapped", "City or Municipality"),
    ("dropdownstate", "State / Province", "State", "State", "Text", "Mapped", "State / Province code or full name"),
    ("zip", "Zip / Postal Code", "Zip / Postal Code", "Zip_Postal_Code", "Text", "Mapped", "Postal code"),
    ("country", "Country", "Country", "Country", "Text", "Mapped", "ISO Country code or name"),
    ("addrphone", "Address Phone", "Phone", "Phone", "Phone", "Mapped", "Direct telephone for this clinic/address"),
    ("attention", "Attention", "Attention", "Attention", "Text", "Mapped", "Care-of or staff attention recipient"),
    ("addressee", "Addressee", "Addressee", "Addressee", "Text", "Mapped", "Company or recipient display name")
]

# 2. Licenses (Subform)
license_rows = [
    ("id", "License Record ID", "License ID", "License_ID", "Text", "Mapped", "Unique license internal key"),
    ("custrecord_license_type", "License Type", "License Type", "License_Type", "Picklist", "Mapped", "LMT, PT, OT, DC, DO, MD etc."),
    ("custrecord_license_state", "License State", "State", "State", "Text", "Mapped", "Issuing state jurisdiction"),
    ("custrecord_license_number", "License Number", "License Number", "License_Number", "Text", "Mapped", "Official professional license registration #"),
    ("custrecord_license_expiration", "License Expiration Date", "Expiration Date", "Expiration_Date", "Date", "Mapped", "License renewal / expiration tracking"),
    ("custrecord_license_verified", "License Verified", "Verified", "Verified", "Boolean", "Mapped", "Staff verification audit flag"),
    ("custrecord_license_notes", "License Notes", "Notes", "Notes", "Text", "Mapped", "Additional verification notes or CEU remarks")
]

# 3. Certifications (Subform)
cert_rows = [
    ("id", "Certification Record ID", "Checklist Record ID", "Record_ID", "Text", "Mapped", "Unique certification checklist key"),
    ("custrecord_cert_track", "Certification Track", "Track", "Track", "Picklist", "Mapped", "CST Techniques, CST Diplomate, VM, etc."),
    ("custrecord_cert_requirement", "Requirement Name", "Requirement", "Requirement", "Text", "Mapped", "Class completion, Case study, Exam etc."),
    ("custrecord_cert_status", "Requirement Status", "Status", "Status", "Picklist", "Mapped", "Completed, Pending, Waived, In Progress"),
    ("custrecord_cert_completion_date", "Date Completed", "Completion Date", "Completion_Date", "Date", "Mapped", "Official date requirement was satisfied"),
    ("custrecord_cert_examiner", "Examiner / Evaluator", "Examiner", "Examiner", "Lookup / Text", "Mapped", "Faculty member or instructor who verified"),
    ("custrecord_cert_score", "Exam Score", "Score", "Score", "Text", "Mapped", "Written / practical exam grade or pass score"),
    ("custrecord_cert_notes", "Certification Remarks", "Remarks", "Remarks", "Text", "Mapped", "Case study review details & observations")
]

# 4. Classes Taken (Subform)
classes_taken_rows = [
    ("tranid", "Invoice / Order #", "Class Registration Number", "Class_Registration_Number", "Text", "Mapped", "Reference to the original registration invoice"),
    ("item", "Course / Class Code", "Class Code", "Class_Code", "Lookup / Text", "Mapped", "CS1, CS2, SER1, VM1, etc."),
    ("trandate", "Attendance / Class Date", "Class Date", "Class_Date", "Date", "Mapped", "Date the seminar was taken"),
    ("custcol_class_location", "Class Location", "Location", "Location", "Text", "Mapped", "City, state, or venue location"),
    ("custcol_instructor", "Primary Instructor", "Instructor", "Instructor", "Lookup / Text", "Mapped", "Lead educator or presenter"),
    ("custcol_ceu_earned", "CEUs Earned", "CEU Credits", "CEU_Credits", "Decimal", "Mapped", "Continuing Education Units awarded"),
    ("custcol_attendance_status", "Attendance Status", "Status", "Status", "Picklist", "Mapped", "Attended, Completed, Incomplete, Cancelled"),
    ("custcol_is_retake", "Is Retake / Review", "Is Retake", "Is_Retake", "Boolean", "Mapped", "Audit flag for repeating clinician")
]

# 5. Future Class Registration (Subform)
future_class_rows = [
    ("tranid", "Order / Booking #", "Order Number", "Order_Number", "Text", "Mapped", "Booking transaction reference"),
    ("item", "Future Course Code", "Course Code", "Course_Code", "Lookup / Text", "Mapped", "Upcoming seminar course identifier"),
    ("custcol_future_class_date", "Scheduled Class Date", "Class Date", "Class_Date", "Date", "Mapped", "Scheduled start date of future workshop"),
    ("custcol_future_location", "Scheduled Location", "City / Venue", "City_Venue", "Text", "Mapped", "City/Venue of the upcoming class"),
    ("custcol_deposit_paid", "Deposit Amount Paid", "Deposit Paid", "Deposit_Paid", "Currency", "Mapped", "Advance reservation fee or deposit"),
    ("custcol_balance_remaining", "Balance Remaining", "Balance Due", "Balance_Due", "Currency", "Mapped", "Outstanding tuition fee"),
    ("custcol_reg_status", "Enrollment Status", "Registration Status", "Registration_Status", "Picklist", "Mapped", "Registered, Waitlisted, Confirmed")
]

# 6. Class Codes (Master Catalog)
class_codes_rows = [
    ("id", "Class Code Internal ID", "Class Code ID", "Class_Code_ID", "Text", "Mapped", "Primary unique key"),
    ("name", "Class Code Name", "Class Code Name", "Name", "Text", "Mapped", "e.g., 'CS1', 'SER1', 'VM1'"),
    ("custrecord_class_title", "Full Course Title", "Full Title", "Full_Title", "Text", "Mapped", "CranioSacral Therapy 1"),
    ("custrecord_curriculum_category", "Curriculum Family", "Curriculum Category", "Curriculum_Category", "Lookup", "Upledger, Barral, D'Ambrogio, Chikly"),
    ("custrecord_prerequisite_codes", "Prerequisite Class Codes", "Prerequisites", "Prerequisites", "Multi-Select", "Mapped", "Required foundational classes"),
    ("custrecord_ceu_credits_standard", "Standard CEUs", "Standard CEUs", "Standard_CEUs", "Decimal", "Mapped", "Accredited CE hours"),
    ("custrecord_tuition_regular", "Regular Tuition", "Regular Tuition", "Regular_Tuition", "Currency", "Mapped", "Base workshop enrollment price"),
    ("custrecord_tuition_earlybird", "Early Bird Tuition", "Early Bird Tuition", "Early_Bird_Tuition", "Currency", "Mapped", "Discounted registration tier"),
    ("custrecord_class_active", "Class Code Active", "Active", "Active", "Boolean", "Mapped", "Whether course is currently offered")
]

# 7. Curriculum Master
curriculum_rows = [
    ("id", "Curriculum Record ID", "Curriculum ID", "Curriculum_ID", "Text", "Mapped", "Unique curriculum identifier"),
    ("name", "Curriculum Modality Name", "Modality Name", "Name", "Text", "Mapped", "CranioSacral Therapy, Visceral Manipulation, etc."),
    ("custrecord_curriculum_director", "Program Director", "Program Director", "Program_Director", "Lookup / Text", "Mapped", "Curriculum dean or faculty lead"),
    ("custrecord_curriculum_code_prefix", "Class Code Prefix", "Code Prefix", "Code_Prefix", "Text", "Mapped", "CS, VM, NM, LDT, LT"),
    ("custrecord_diplomate_track_avail", "Diplomate Track Available", "Diplomate Track", "Diplomate_Track", "Boolean", "Mapped", "Whether diplomate credential is offered"),
    ("custrecord_curriculum_description", "Modality Overview", "Description", "Description", "Textarea", "Mapped", "Academic course description and scope")
]

# 8. International Affiliates & Sponsors (Subform)
intl_affiliates_rows = [
    ("id", "Affiliation Link ID", "Affiliate Link ID", "Affiliate_Link_ID", "Text", "Mapped", "Unique satellite affiliation key"),
    ("custrecord_affiliate_org_name", "Satellite Organization Name", "Affiliate Organization", "Affiliate_Organization", "Text", "Mapped", "International partner institute / clinic"),
    ("custrecord_affiliate_country", "Country", "Country", "Country", "Text", "Mapped", "Country location of affiliate"),
    ("custrecord_affiliate_contact_person", "Primary Contact Person", "Contact Person", "Contact_Person", "Text", "Mapped", "Lead international coordinator"),
    ("custrecord_affiliate_website", "Affiliate Website URL", "Website", "Website", "URL", "Mapped", "Affiliate portal / local site"),
    ("custrecord_affiliate_status", "Affiliation Status", "Status", "Status", "Picklist", "Mapped", "Active, Inactive, Pending Renewal")
]

# Execute additions
add_mapping_sheet(
    "Addresses (Subform)",
    "Mapping of NetSuite Customer Addressbook to Zoho CRM 'Address_information' Subform (1:Many)",
    STANDARD_HEADERS,
    address_rows
)

add_mapping_sheet(
    "Licenses (Subform)",
    "Mapping of NetSuite Professional Licenses to Zoho CRM 'License_Information' Subform (1:Many)",
    STANDARD_HEADERS,
    license_rows
)

add_mapping_sheet(
    "Certifications (Subform)",
    "Mapping of NetSuite Certification Checklist to Zoho CRM 'Certification_Checklist' Subform (1:Many)",
    STANDARD_HEADERS,
    cert_rows
)

add_mapping_sheet(
    "Classes Taken (Subform)",
    "Mapping of NetSuite Historic Course Lines to Zoho CRM 'Classes_Taken' Subform (1:Many)",
    STANDARD_HEADERS,
    classes_taken_rows
)

add_mapping_sheet(
    "Future Class Reg (Subform)",
    "Mapping of NetSuite Future Course Registrations to Zoho CRM 'Future_Class_Registration' Subform (1:Many)",
    STANDARD_HEADERS,
    future_class_rows
)

add_mapping_sheet(
    "Class Codes (Catalog)",
    "Mapping of NetSuite Class Codes / Catalog to Zoho CRM 'Class_Codes' Module",
    STANDARD_HEADERS,
    class_codes_rows
)

add_mapping_sheet(
    "Curriculum Master",
    "Mapping of NetSuite Curriculum / Modalities to Zoho CRM 'Curriculum_Master' Module",
    STANDARD_HEADERS,
    curriculum_rows
)

add_mapping_sheet(
    "Intl Affiliates (Subform)",
    "Mapping of NetSuite International Satellite Affiliations to Zoho CRM 'International_Affiliates_Sponsors'",
    STANDARD_HEADERS,
    intl_affiliates_rows
)

wb.save(EXCEL_PATH)
print("\n[SUCCESS] Saved updated workbook to:", EXCEL_PATH)
print("Final sheet list in v001:", wb.sheetnames)
