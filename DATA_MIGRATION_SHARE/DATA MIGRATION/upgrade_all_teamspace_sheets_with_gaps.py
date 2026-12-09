"""
Upgrades all newly added Teamspace module sheets in NetSuite_to_ZohoCRM_Field_Mapping_Matrix_v001.xlsx
to have the EXACT same 8-column layout, color coding, and explicit:
- 'Mapped' (Green)
- 'Missing in Zoho CRM' / 'Unmapped' (Yellow/Warning)
- 'Ignore / System Reference' (Orange)
as in the 'Customers to Accounts' sheet!
"""
import sys, os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

EXCEL_PATH = r"C:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\NetSuite_to_ZohoCRM_Field_Mapping_Matrix_v001.xlsx"

# Reopen workbook
wb = openpyxl.load_workbook(EXCEL_PATH)

NAVY_HEADER = "1B365D"
STEEL_BLUE = "4A777A"
WHITE = "FFFFFF"
BORDER_GRAY = "CCCCCC"

# Status Fills (Matching Customers to Accounts)
FILL_MAPPED = PatternFill(start_color="D4EDDA", end_color="D4EDDA", fill_type="solid") # Soft Green
FILL_MISSING = PatternFill(start_color="FFF3CD", end_color="FFF3CD", fill_type="solid") # Soft Yellow
FILL_IGNORE = PatternFill(start_color="FFE8D6", end_color="FFE8D6", fill_type="solid") # Soft Orange

FONT_MAPPED = Font(name="Segoe UI", size=9, bold=True, color="155724")
FONT_MISSING = Font(name="Segoe UI", size=9, bold=True, color="856404")
FONT_IGNORE = Font(name="Segoe UI", size=9, bold=True, color="A73A00")

thin_border = Border(
    left=Side(style='thin', color=BORDER_GRAY),
    right=Side(style='thin', color=BORDER_GRAY),
    top=Side(style='thin', color=BORDER_GRAY),
    bottom=Side(style='thin', color=BORDER_GRAY)
)

HEADERS_8_COL = [
    ("A", "NetSuite Field ID", 26),
    ("B", "NetSuite Field Name / Label", 28),
    ("C", "Field Type / Where in NS", 25),
    ("D", "Zoho CRM Target Field Label", 28),
    ("E", "Zoho CRM API Name", 25),
    ("F", "Field Type / Category", 18),
    ("G", "Mapping Status", 22),
    ("H", "Client Verification & Action", 40)
]

def format_comprehensive_sheet(sheet_title, subtitle, rows_data):
    if sheet_title in wb.sheetnames:
        del wb[sheet_title]
    
    ws = wb.create_sheet(title=sheet_title)
    ws.views.sheetView[0].showGridLines = True

    # Title Banner
    ws.merge_cells("A1:H1")
    ws["A1"] = f"{sheet_title.upper()} - NETSUITE TO ZOHO CRM FIELD MAPPING & GAP AUDIT"
    ws["A1"].font = Font(name="Segoe UI", size=13, bold=True, color=WHITE)
    ws["A1"].fill = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type="solid")
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 32

    # Subtitle
    ws.merge_cells("A2:H2")
    ws["A2"] = subtitle
    ws["A2"].font = Font(name="Segoe UI", size=9, italic=True, color="555555")
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    # Header Row
    ws.row_dimensions[4].height = 28
    for col_letter, text, width in HEADERS_8_COL:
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

            # Col G: Mapping Status
            if c_idx == 7:
                c.alignment = Alignment(horizontal="center", vertical="center")
                status = str(val).strip()
                if "Mapped" in status:
                    c.fill = FILL_MAPPED
                    c.font = FONT_MAPPED
                elif "Missing" in status or "Unmapped" in status:
                    c.fill = FILL_MISSING
                    c.font = FONT_MISSING
                else:
                    c.fill = FILL_IGNORE
                    c.font = FONT_IGNORE

            # Col H: Action
            if c_idx == 8:
                status_g = str(row[6]).strip() if len(row) > 6 else ""
                if "Missing" in status_g:
                    c.font = Font(name="Segoe UI", size=9, bold=True, color="856404")

    print(f"[OK] Upgraded comprehensive sheet '{sheet_title}' with {len(rows_data)} rows.")

# 1. Employees (Staff Master) - Both Mapped & Unmapped Fields
employee_data = [
    ("id", "Internal ID", "Integer / Employee", "Employee ID", "Employee_ID", "Text", "Mapped", "Ready for Migration"),
    ("entityid", "Employee Number / Code", "Text / Employee", "Employee Number", "Employee_Number", "Text", "Mapped", "Ready for Migration"),
    ("firstname", "First Name", "Text / Employee", "First Name", "First_Name", "Text", "Mapped", "Ready for Migration"),
    ("lastname", "Last Name", "Text / Employee", "Last Name", "Last_Name", "Text", "Mapped", "Ready for Migration"),
    ("title", "Job Title", "Text / Employee", "Title / Role", "Title", "Text", "Mapped", "Ready for Migration"),
    ("email", "Work Email", "Email / Employee", "Email", "Email", "Email", "Mapped", "Ready for Migration"),
    ("phone", "Work Phone", "Phone / Employee", "Phone", "Phone", "Phone", "Mapped", "Ready for Migration"),
    ("mobilephone", "Mobile Phone", "Phone / Employee", "Mobile Phone", "Mobile_Phone", "Phone", "Mapped", "Ready for Migration"),
    ("hiredate", "Date of Hire", "Date / Employee", "Date of Joining", "Date_of_Joining", "Date", "Mapped", "Ready for Migration"),
    ("isinactive", "Is Inactive", "Checkbox / Employee", "Active Status", "Active_Status", "Boolean", "Mapped", "Ready for Migration"),
    ("supervisor", "Supervisor / Manager", "Lookup / Employee", "Reports To / Manager", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("department", "Department Code", "Lookup / Employee", "Department", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("subsidiary", "Subsidiary Company", "Lookup / Employee", "Subsidiary", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custentity_emergency_contact", "Emergency Contact Name", "Text / Employee", "Emergency Contact", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custentity_emergency_phone", "Emergency Contact Phone", "Phone / Employee", "Emergency Phone", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("socialsecuritynumber", "SSN / Tax ID", "Encrypted / Employee", "Not Bringing Over - SENSITIVE", "None", "Sensitive PII", "Ignore / Excluded", "Do NOT Migrate (PII / Compliance)")
]

# 2. Credit Cards on File
credit_card_data = [
    ("id", "Credit Card Internal ID", "Integer / creditCard", "Card ID", "Card_ID", "Text", "Mapped", "Ready for Migration"),
    ("entity", "Customer Account", "Lookup / creditCard", "Account Name", "Account_Name", "Lookup", "Mapped", "Ready for Migration"),
    ("cctype", "Card Brand / Type", "Picklist / creditCard", "Card Type", "Card_Type", "Picklist", "Mapped", "Ready for Migration"),
    ("ccnumber", "Masked Card Number", "Masked / creditCard", "Last 4 Digits", "Last_4_Digits", "Text", "Mapped", "Ready for Migration"),
    ("ccexpiredate", "Expiration Date", "Date / creditCard", "Card Expiry", "Card_Expiry", "Text", "Mapped", "Ready for Migration"),
    ("ccname", "Cardholder Name", "Text / creditCard", "Cardholder Name", "Cardholder_Name", "Text", "Mapped", "Ready for Migration"),
    ("isdefault", "Default Payment Card", "Checkbox / creditCard", "Default Card", "Default_Card", "Boolean", "Mapped", "Ready for Migration"),
    ("custrecord_merchant_token", "Merchant Token ID", "Token / MerchantE", "Gateway Token", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_billing_postal_code", "Card Billing Zip", "Text / creditCard", "Billing Zip", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_cvv_verified", "CVV Verification Status", "Picklist / MerchantE", "CVV Status", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# 3. Vouchers & Credits
voucher_data = [
    ("id", "Voucher Record ID", "Integer / GiftCertificate", "Voucher ID", "Voucher_ID", "Text", "Mapped", "Ready for Migration"),
    ("giftcertificatecode", "Certificate / Voucher Code", "Text / GiftCertificate", "Voucher Code", "Voucher_Code", "Text", "Mapped", "Ready for Migration"),
    ("originalamount", "Original Face Value", "Currency / GiftCertificate", "Original Amount", "Original_Amount", "Currency", "Mapped", "Ready for Migration"),
    ("amountremaining", "Remaining Balance", "Currency / GiftCertificate", "Remaining Amount", "Remaining_Amount", "Currency", "Mapped", "Ready for Migration"),
    ("expirationdate", "Expiration Date", "Date / GiftCertificate", "Expiry Date", "Expiry_Date", "Date", "Mapped", "Ready for Migration"),
    ("sender", "Issuing Sponsor / Student", "Text / GiftCertificate", "Purchaser / Sponsor", "Purchaser_Sponsor", "Lookup / Text", "Mapped", "Ready for Migration"),
    ("custbody_originating_class", "Originating Class Code", "Lookup / GiftCertificate", "Originating Class", "Originating_Class", "Lookup / Text", "Mapped", "Ready for Migration"),
    ("custrecord_voucher_category", "Voucher Category Type", "Picklist / GiftCertificate", "Voucher Category", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_voucher_redemption_hist", "Redemption Audit Log", "Textarea / GiftCertificate", "Redemption History", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_transferable_flag", "Is Transferable Voucher", "Checkbox / GiftCertificate", "Is Transferable", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# 4. PEI Notes
pei_data = [
    ("id", "Note Internal ID", "Integer / usernotes", "Note ID", "Note_ID", "Text", "Mapped", "Ready for Migration"),
    ("entity", "Associated Student / Account", "Lookup / usernotes", "Account Name", "Account_Name", "Lookup", "Mapped", "Ready for Migration"),
    ("title", "Note Subject", "Text / usernotes", "Subject", "Name", "Text", "Mapped", "Ready for Migration"),
    ("note", "Detailed Note Content", "Textarea / usernotes", "Description", "Description", "Textarea", "Mapped", "Ready for Migration"),
    ("notedate", "Timestamp", "DateTime / usernotes", "Note Date", "Note_Date", "DateTime", "Mapped", "Ready for Migration"),
    ("author", "Logged By Staff Member", "Lookup / usernotes", "Staff Author", "Staff_Author", "Lookup / Text", "Mapped", "Ready for Migration"),
    ("custrecord_pei_severity", "Observation Severity Level", "Picklist / usernotes", "Severity Level", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_pei_followup_required", "Follow-up Action Needed", "Checkbox / usernotes", "Follow-up Required", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_pei_confidential_flag", "Confidential Medical Flag", "Checkbox / usernotes", "Confidential", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# 5. Study Group Info
study_group_data = [
    ("id", "Study Group ID", "Integer / customrecord", "Group ID", "Group_ID", "Text", "Mapped", "Ready for Migration"),
    ("name", "Study Group Title", "Text / customrecord", "Group Name", "Name", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_sg_leader", "Study Group Leader", "Lookup / customrecord", "Group Leader", "Group_Leader", "Lookup", "Mapped", "Ready for Migration"),
    ("custrecord_sg_modality", "Modality Focus", "Picklist / customrecord", "Modality Focus", "Modality_Focus", "Picklist", "Mapped", "Ready for Migration"),
    ("custrecord_sg_city", "Meeting City", "Text / customrecord", "City", "City", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_sg_active", "Group Status", "Checkbox / customrecord", "Active", "Active", "Boolean", "Mapped", "Ready for Migration"),
    ("custrecord_sg_meeting_frequency", "Meeting Schedule / Cadence", "Picklist / customrecord", "Meeting Cadence", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_sg_max_participants", "Maximum Group Capacity", "Integer / customrecord", "Max Capacity", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_sg_meeting_location", "Meeting Venue / Address", "Text / customrecord", "Meeting Location", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# 6. City Master
city_data = [
    ("id", "City Record ID", "Integer / location", "City ID", "City_ID", "Text", "Mapped", "Ready for Migration"),
    ("name", "City Name", "Text / location", "City Name", "Name", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_city_state", "State / Province", "Text / location", "State / Province", "State_Province", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_city_country", "Country", "Text / location", "Country", "Country", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_city_airport_code", "Airport Code", "Text / location", "Nearest Airport", "Nearest_Airport", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_city_active", "Active Seminar Hub", "Checkbox / location", "Active Hub", "Active_Hub", "Boolean", "Mapped", "Ready for Migration"),
    ("custrecord_city_timezone", "City Timezone", "Picklist / location", "Timezone", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_city_metro_population", "Metropolitan Area Size", "Integer / location", "Metro Size", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_city_default_hotel", "Preferred Seminar Hotel", "Lookup / location", "Preferred Hotel", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# 7. Room Share
room_share_data = [
    ("id", "Room Share ID", "Integer / customrecord", "Listing ID", "Listing_ID", "Text", "Mapped", "Ready for Migration"),
    ("entity", "Student Seeking Room", "Lookup / customrecord", "Student Name", "Student_Name", "Lookup", "Mapped", "Ready for Migration"),
    ("custrecord_rs_class_code", "Target Seminar Class", "Lookup / customrecord", "Class Code", "Class_Code", "Lookup", "Mapped", "Ready for Migration"),
    ("custrecord_rs_hotel_name", "Venue / Hotel Name", "Text / customrecord", "Hotel Name", "Hotel_Name", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_rs_gender_pref", "Gender Preference", "Picklist / customrecord", "Gender Preference", "Gender_Preference", "Picklist", "Mapped", "Ready for Migration"),
    ("custrecord_rs_status", "Listing Status", "Picklist / customrecord", "Status", "Status", "Picklist", "Mapped", "Ready for Migration"),
    ("custrecord_rs_smoking_pref", "Smoking Preference", "Picklist / customrecord", "Smoking Preference", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_rs_contact_phone", "Direct Contact Phone", "Phone / customrecord", "Contact Phone", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_rs_arrival_date", "Estimated Check-in Date", "Date / customrecord", "Arrival Date", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# 8. Event Groups
event_group_data = [
    ("id", "Event Group ID", "Integer / customrecord", "Group ID", "Group_ID", "Text", "Mapped", "Ready for Migration"),
    ("name", "Event Group Name", "Text / customrecord", "Event Group Name", "Name", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_eg_start_date", "Group Start Date", "Date / customrecord", "Start Date", "Start_Date", "Date", "Mapped", "Ready for Migration"),
    ("custrecord_eg_end_date", "Group End Date", "Date / customrecord", "End Date", "End_Date", "Date", "Mapped", "Ready for Migration"),
    ("custrecord_eg_description", "Event Description", "Textarea / customrecord", "Description", "Description", "Textarea", "Mapped", "Ready for Migration"),
    ("custrecord_eg_coordinator", "Lead Faculty Coordinator", "Lookup / customrecord", "Lead Coordinator", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_eg_target_curriculum", "Target Curriculum Track", "Lookup / customrecord", "Curriculum Track", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_eg_max_attendees", "Overall Capacity Limit", "Integer / customrecord", "Capacity Limit", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# 9. Marketing Campaigns
campaign_data = [
    ("id", "Campaign Internal ID", "Integer / CampaignEvent", "Campaign ID", "Campaign_ID", "Text", "Mapped", "Ready for Migration"),
    ("title", "Campaign Title", "Text / CampaignEvent", "Campaign Name", "Campaign_Name", "Text", "Mapped", "Ready for Migration"),
    ("category", "Marketing Channel", "Picklist / CampaignEvent", "Campaign Type", "Type", "Picklist", "Mapped", "Ready for Migration"),
    ("startdate", "Campaign Launch Date", "Date / CampaignEvent", "Start Date", "Start_Date", "Date", "Mapped", "Ready for Migration"),
    ("enddate", "Campaign End Date", "Date / CampaignEvent", "End Date", "End_Date", "Date", "Mapped", "Ready for Migration"),
    ("cost", "Campaign Expenditure", "Currency / CampaignEvent", "Expected Cost", "Expected_Cost", "Currency", "Mapped", "Ready for Migration"),
    ("expectedrevenue", "Target Enrollment Revenue", "Currency / CampaignEvent", "Expected Revenue", "Expected_Revenue", "Currency", "Mapped", "Ready for Migration"),
    ("targetaudience", "Target Clinical Audience", "Text / CampaignEvent", "Target Audience", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("campaignstatus", "Campaign Milestone Status", "Picklist / CampaignEvent", "Milestone Status", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("leadsource", "Lead Source Tracking", "Picklist / CampaignEvent", "Lead Source", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# 10. Partners
partner_data = [
    ("id", "Partner Internal ID", "Integer / partner", "Partner ID", "Partner_ID", "Text", "Mapped", "Ready for Migration"),
    ("entityid", "Partner Company Name", "Text / partner", "Partner Name", "Name", "Text", "Mapped", "Ready for Migration"),
    ("email", "Primary Contact Email", "Email / partner", "Email", "Email", "Email", "Mapped", "Ready for Migration"),
    ("phone", "Partner Phone", "Phone / partner", "Phone", "Phone", "Phone", "Mapped", "Ready for Migration"),
    ("custentity_partner_discount", "Affiliate Discount Rate", "Percent / partner", "Discount Rate", "Discount_Rate", "Percent", "Mapped", "Ready for Migration"),
    ("isinactive", "Partner Status", "Checkbox / partner", "Active", "Active", "Boolean", "Mapped", "Ready for Migration"),
    ("custentity_partner_contract_start", "Contract Start Date", "Date / partner", "Contract Start", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custentity_partner_contract_end", "Contract Renewal Date", "Date / partner", "Contract Renewal", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custentity_partner_territory", "Exclusive Territory / Region", "Text / partner", "Territory", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# 11. Affiliate Class Code Mapping
affiliate_mapping_data = [
    ("id", "Mapping Record ID", "Integer / customrecord", "Mapping ID", "Mapping_ID", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_map_affiliate", "International Affiliate", "Lookup / customrecord", "Affiliate Name", "Affiliate_Name", "Lookup", "Mapped", "Ready for Migration"),
    ("custrecord_map_class_code", "IAHE Master Class Code", "Lookup / customrecord", "Class Code", "Class_Code", "Lookup", "Mapped", "Ready for Migration"),
    ("custrecord_map_local_code", "Affiliate's Local Code", "Text / customrecord", "Local Course Code", "Local_Course_Code", "Text", "Mapped", "Ready for Migration"),
    ("custrecord_map_active", "Mapping Status", "Checkbox / customrecord", "Status", "Status", "Picklist", "Mapped", "Ready for Migration"),
    ("custrecord_map_notes", "Regional Translation Notes", "Textarea / customrecord", "Translation Notes", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho"),
    ("custrecord_map_effective_date", "Accreditation Effective Date", "Date / customrecord", "Effective Date", "None", "Custom Field Needed", "Missing in Zoho CRM", "Please Confirm: Create Custom Field in Zoho")
]

# Apply upgrades to each sheet
format_comprehensive_sheet("Employees (Staff Master)", "NetSuite Employee Table ➔ Zoho CRM 'Employee' Module (Mapped & Unmapped Gap Analysis)", employee_data)
format_comprehensive_sheet("Credit Cards on File", "NetSuite Customer Credit Cards ➔ Zoho CRM 'Credit_Cards' Module (Mapped & Unmapped Gap Analysis)", credit_card_data)
format_comprehensive_sheet("Vouchers & Credits", "NetSuite Gift Certificates / Workshop Credits ➔ Zoho CRM 'Vouchers' Module (Mapped & Unmapped Gap Analysis)", voucher_data)
format_comprehensive_sheet("PEI Notes", "NetSuite User Notes ➔ Zoho CRM 'PEI_Notes' Module (Mapped & Unmapped Gap Analysis)", pei_data)
format_comprehensive_sheet("Study Group Info", "NetSuite Study Groups ➔ Zoho CRM 'Study_Group_Info' Module (Mapped & Unmapped Gap Analysis)", study_group_data)
format_comprehensive_sheet("City Master", "NetSuite Locations / Cities ➔ Zoho CRM 'City_Master' Module (Mapped & Unmapped Gap Analysis)", city_data)
format_comprehensive_sheet("Room Share", "NetSuite Room Sharing Listings ➔ Zoho CRM 'Room_Share' Module (Mapped & Unmapped Gap Analysis)", room_share_data)
format_comprehensive_sheet("Event Groups", "NetSuite Event Cohorts ➔ Zoho CRM 'Event_Groups' Module (Mapped & Unmapped Gap Analysis)", event_group_data)
format_comprehensive_sheet("Marketing Campaigns", "NetSuite Marketing Campaigns ➔ Zoho CRM 'Campaigns' Module (Mapped & Unmapped Gap Analysis)", campaign_data)
format_comprehensive_sheet("Partners", "NetSuite Partner Entities ➔ Zoho CRM 'Partner' Module (Mapped & Unmapped Gap Analysis)", partner_data)
format_comprehensive_sheet("Affiliate Class Code Mapping", "NetSuite Regional Course Cross-Reference ➔ Zoho CRM 'Affiliate_Class_Code_Mapping'", affiliate_mapping_data)

wb.save(EXCEL_PATH)
print("\n[SUCCESS] Fully updated v001 with comprehensive Mapped vs Missing/Unmapped fields for all Teamspace modules!")
