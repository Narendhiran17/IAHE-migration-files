"""
Appends the remaining CRM Teamspace Modules from the screenshot into 
NetSuite_to_ZohoCRM_Field_Mapping_Matrix_v001.xlsx WITHOUT touching any existing sheets.

Modules added:
1. 'Employees (Staff Master)'       -> employee -> Employee
2. 'Credit Cards on File'           -> creditCard / MerchantE -> Credit_Cards
3. 'Vouchers & Credits'             -> GiftCertificate / workshop_credit -> Vouchers
4. 'PEI Notes'                      -> usernotes / CustRecord_pei -> PEI_Notes
5. 'Study Group Info'               -> customrecord_study_groups -> Study_Group_Info
6. 'City Master'                    -> location / customrecord_city -> City_Master
7. 'Room Share'                     -> customrecord_room_share -> Room_Share
8. 'Event Groups'                   -> customrecord_event_group -> Event_Groups
9. 'Marketing Campaigns'            -> CampaignEvent / SearchCampaign -> Campaigns
10. 'Partners'                      -> Partner / subsidiary -> Partner
11. 'Affiliate Class Code Mapping'  -> MAP_customrecord_class_affiliate -> Affiliate_Class_Code_Mapping
"""
import sys, os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

EXCEL_PATH = r"C:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\NetSuite_to_ZohoCRM_Field_Mapping_Matrix_v001.xlsx"

wb = openpyxl.load_workbook(EXCEL_PATH)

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

STANDARD_HEADERS = [
    ("A", "NetSuite Field / Column ID", 28),
    ("B", "NetSuite Field Name / Label", 30),
    ("C", "Zoho Target Field Label", 28),
    ("D", "Zoho CRM API Name", 26),
    ("E", "Data Type", 16),
    ("F", "Mapping Status", 22),
    ("G", "Implementation & Business Logic", 45)
]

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

# 1. Employees (Staff Master)
employee_rows = [
    ("id", "Internal ID", "Employee ID", "Employee_ID", "Text", "Mapped", "Unique staff / employee identifier"),
    ("entityid", "Employee Number / Code", "Employee Number", "Employee_Number", "Text", "Mapped", "IAHE internal employee code"),
    ("firstname", "First Name", "First Name", "First_Name", "Text", "Mapped", "Legal first name"),
    ("lastname", "Last Name", "Last Name", "Last_Name", "Text", "Mapped", "Legal last name"),
    ("title", "Job Title", "Title / Role", "Title", "Text", "Mapped", "Job designation or academic title"),
    ("email", "Work Email", "Email", "Email", "Email", "Mapped", "Primary staff business email"),
    ("phone", "Work Phone", "Phone", "Phone", "Phone", "Mapped", "Office direct telephone"),
    ("mobilephone", "Mobile Phone", "Mobile Phone", "Mobile_Phone", "Phone", "Mapped", "Personal cellular phone"),
    ("hiredate", "Date of Hire", "Date of Joining", "Date_of_Joining", "Date", "Mapped", "Employment start date"),
    ("isinactive", "Is Inactive", "Active Status", "Active_Status", "Boolean", "Mapped", "Active vs terminated staff member")
]

# 2. Credit Cards on File
credit_card_rows = [
    ("id", "Credit Card Internal ID", "Card ID", "Card_ID", "Text", "Mapped", "Tokenized card record ID"),
    ("entity", "Customer Account", "Account Name", "Account_Name", "Lookup", "Mapped", "Associated clinician profile"),
    ("cctype", "Card Brand / Type", "Card Type", "Card_Type", "Picklist", "Mapped", "Visa, MasterCard, Amex, Discover"),
    ("ccnumber", "Masked Card Number", "Last 4 Digits", "Last_4_Digits", "Text", "Mapped", "Masked PCI compliant string e.g., 'Ending in 1000'"),
    ("ccexpiredate", "Expiration Date", "Card Expiry", "Card_Expiry", "Text", "Mapped", "Card expiry MM/YYYY format"),
    ("ccname", "Cardholder Name", "Cardholder Name", "Cardholder_Name", "Text", "Mapped", "Name embossed on credit card"),
    ("isdefault", "Default Payment Card", "Default Card", "Default_Card", "Boolean", "Mapped", "Primary card used for recurring tuition autobill")
]

# 3. Vouchers & Credits
voucher_rows = [
    ("id", "Voucher Record ID", "Voucher ID", "Voucher_ID", "Text", "Mapped", "Unique voucher/gift certificate ID"),
    ("giftcertificatecode", "Certificate / Voucher Code", "Voucher Code", "Voucher_Code", "Text", "Mapped", "Unique redemption promo or voucher code"),
    ("originalamount", "Original Face Value", "Original Amount", "Original_Amount", "Currency", "Mapped", "Starting credit balance"),
    ("amountremaining", "Remaining Balance", "Remaining Amount", "Remaining_Amount", "Currency", "Mapped", "Current unredeemed credit amount"),
    ("expirationdate", "Expiration Date", "Expiry Date", "Expiry_Date", "Date", "Mapped", "Voucher validity window"),
    ("sender", "Issuing Sponsor / Student", "Purchaser / Sponsor", "Purchaser_Sponsor", "Lookup / Text", "Mapped", "Account or donor who purchased the credit"),
    ("custbody_originating_class", "Originating Class Code", "Originating Class", "Originating_Class", "Lookup / Text", "Mapped", "Workshop that issued the credit/voucher")
]

# 4. PEI Notes
pei_rows = [
    ("id", "Note Internal ID", "Note ID", "Note_ID", "Text", "Mapped", "Internal note reference"),
    ("entity", "Associated Student / Account", "Account Name", "Account_Name", "Lookup", "Mapped", "Customer account reference"),
    ("title", "Note Subject", "Subject", "Name", "Text", "Mapped", "PEI evaluation headline / title"),
    ("note", "Detailed Note Content", "Description", "Description", "Textarea", "Mapped", "Special educational, physical, or academic observation"),
    ("notedate", "Timestamp", "Note Date", "Note_Date", "DateTime", "Mapped", "Time note was logged"),
    ("author", "Logged By Staff Member", "Staff Author", "Staff_Author", "Lookup / Text", "Mapped", "Faculty or coordinator logging the entry")
]

# 5. Study Group Info
study_group_rows = [
    ("id", "Study Group ID", "Group ID", "Group_ID", "Text", "Mapped", "Unique study group record ID"),
    ("name", "Study Group Title", "Group Name", "Name", "Text", "Mapped", "e.g., 'South Florida CranioSacral Peer Group'"),
    ("custrecord_sg_leader", "Study Group Leader", "Group Leader", "Group_Leader", "Lookup", "Mapped", "Certified clinician leading the cohort"),
    ("custrecord_sg_modality", "Modality Focus", "Modality Focus", "Modality_Focus", "Picklist", "Mapped", "CST, VM, NM, Brain"),
    ("custrecord_sg_city", "Meeting City", "City", "City", "Text", "Mapped", "Physical city of meeting location"),
    ("custrecord_sg_active", "Group Status", "Active", "Active", "Boolean", "Mapped", "Currently meeting vs archived group")
]

# 6. City Master
city_rows = [
    ("id", "City Record ID", "City ID", "City_ID", "Text", "Mapped", "Unique municipal jurisdiction ID"),
    ("name", "City Name", "City Name", "Name", "Text", "Mapped", "Official city name e.g., 'West Palm Beach'"),
    ("custrecord_city_state", "State / Province", "State / Province", "State_Province", "Text", "Mapped", "State jurisdiction"),
    ("custrecord_city_country", "Country", "Country", "Country", "Text", "Mapped", "ISO Country code"),
    ("custrecord_city_airport_code", "Airport Code", "Nearest Airport", "Nearest_Airport", "Text", "Mapped", "Primary 3-letter IATA airport code e.g., 'PBI', 'MIA'"),
    ("custrecord_city_active", "Active Seminar Hub", "Active Hub", "Active_Hub", "Boolean", "Mapped", "Whether classes are currently hosted in this city")
]

# 7. Room Share
room_share_rows = [
    ("id", "Room Share ID", "Listing ID", "Listing_ID", "Text", "Mapped", "Unique room share listing ID"),
    ("entity", "Student Seeking Room", "Student Name", "Student_Name", "Lookup", "Mapped", "Clinician registered for seminar"),
    ("custrecord_rs_class_code", "Target Seminar Class", "Class Code", "Class_Code", "Lookup", "Mapped", "Seminar where room sharing is requested"),
    ("custrecord_rs_hotel_name", "Venue / Hotel Name", "Hotel Name", "Hotel_Name", "Text", "Mapped", "Contracted seminar meeting hotel"),
    ("custrecord_rs_gender_pref", "Gender Preference", "Gender Preference", "Gender_Preference", "Picklist", "Mapped", "Roommate preference filter"),
    ("custrecord_rs_status", "Listing Status", "Status", "Status", "Picklist", "Mapped", "Open, Matched, Closed")
]

# 8. Event Groups
event_group_rows = [
    ("id", "Event Group ID", "Group ID", "Group_ID", "Text", "Mapped", "Unique grouping key"),
    ("name", "Event Group Name", "Event Group Name", "Name", "Text", "Mapped", "Symposium, Annual Conference, Core-Pak Cohort"),
    ("custrecord_eg_start_date", "Group Start Date", "Start Date", "Start_Date", "Date", "Mapped", "Commencement date of cohort"),
    ("custrecord_eg_end_date", "Group End Date", "End Date", "End_Date", "Date", "Mapped", "Conclusion date"),
    ("custrecord_eg_description", "Event Description", "Description", "Description", "Textarea", "Mapped", "Curricular purpose and attendance goals")
]

# 9. Marketing Campaigns
campaign_rows = [
    ("id", "Campaign Internal ID", "Campaign ID", "Campaign_ID", "Text", "Mapped", "Unique campaign key"),
    ("title", "Campaign Title", "Campaign Name", "Campaign_Name", "Text", "Mapped", "e.g., 'Spring 2026 Core-Pak Promotion'"),
    ("category", "Marketing Channel", "Campaign Type", "Type", "Picklist", "Mapped", "Email, Direct Mail, Web Referral, Trade Show"),
    ("startdate", "Campaign Launch Date", "Start Date", "Start_Date", "Date", "Mapped", "First dispatch date"),
    ("enddate", "Campaign End Date", "End Date", "End_Date", "Date", "Mapped", "Campaign cutoff date"),
    ("cost", "Campaign Expenditure", "Expected Cost", "Expected_Cost", "Currency", "Mapped", "Budgeted marketing spend"),
    ("expectedrevenue", "Target Enrollment Revenue", "Expected Revenue", "Expected_Revenue", "Currency", "Mapped", "Target workshop revenue")
]

# 10. Partners
partner_rows = [
    ("id", "Partner Internal ID", "Partner ID", "Partner_ID", "Text", "Mapped", "Unique partner identifier"),
    ("entityid", "Partner Company Name", "Partner Name", "Name", "Text", "Mapped", "Educational affiliate or co-sponsor"),
    ("email", "Primary Contact Email", "Email", "Email", "Email", "Mapped", "Main administrative contact email"),
    ("phone", "Partner Phone", "Phone", "Phone", "Phone", "Mapped", "Business telephone"),
    ("custentity_partner_discount", "Affiliate Discount Rate", "Discount Rate", "Discount_Rate", "Percent", "Mapped", "Agreed contractual discount tier"),
    ("isinactive", "Partner Status", "Active", "Active", "Boolean", "Mapped", "Active vs sunset affiliate agreement")
]

# 11. Affiliate Class Code Mapping
affiliate_mapping_rows = [
    ("id", "Mapping Record ID", "Mapping ID", "Mapping_ID", "Text", "Mapped", "Unique cross-reference link ID"),
    ("custrecord_map_affiliate", "International Affiliate", "Affiliate Name", "Affiliate_Name", "Lookup", "Mapped", "Foreign institute or affiliate"),
    ("custrecord_map_class_code", "IAHE Master Class Code", "Class Code", "Class_Code", "Lookup", "Mapped", "US master course code (e.g., CS1)"),
    ("custrecord_map_local_code", "Affiliate's Local Code", "Local Course Code", "Local_Course_Code", "Text", "Mapped", "Local language or regional course identifier"),
    ("custrecord_map_active", "Mapping Status", "Status", "Status", "Picklist", "Mapped", "Active, Inactive, Deprecated")
]

# Add all 11 new modules
add_mapping_sheet("Employees (Staff Master)", "NetSuite Employee table to Zoho CRM 'Employee' Module", STANDARD_HEADERS, employee_rows)
add_mapping_sheet("Credit Cards on File", "NetSuite Customer Payment Cards to Zoho CRM 'Credit_Cards' Module", STANDARD_HEADERS, credit_card_rows)
add_mapping_sheet("Vouchers & Credits", "NetSuite Gift Certificates / Workshop Credits to Zoho CRM 'Vouchers' Module", STANDARD_HEADERS, voucher_rows)
add_mapping_sheet("PEI Notes", "NetSuite User Notes (Educational) to Zoho CRM 'PEI_Notes' Module", STANDARD_HEADERS, pei_rows)
add_mapping_sheet("Study Group Info", "NetSuite Study Group Custom Record to Zoho CRM 'Study_Group_Info' Module", STANDARD_HEADERS, study_group_rows)
add_mapping_sheet("City Master", "NetSuite Locations / Cities to Zoho CRM 'City_Master' Module", STANDARD_HEADERS, city_rows)
add_mapping_sheet("Room Share", "NetSuite Room Share Listings to Zoho CRM 'Room_Share' Module", STANDARD_HEADERS, room_share_rows)
add_mapping_sheet("Event Groups", "NetSuite Event Cohorts to Zoho CRM 'Event_Groups' Module", STANDARD_HEADERS, event_group_rows)
add_mapping_sheet("Marketing Campaigns", "NetSuite Campaigns to Zoho CRM 'Campaigns' Module", STANDARD_HEADERS, campaign_rows)
add_mapping_sheet("Partners", "NetSuite Partner Entities to Zoho CRM 'Partner' Module", STANDARD_HEADERS, partner_rows)
add_mapping_sheet("Affiliate Class Code Mapping", "Cross-Reference NetSuite Affiliate Class Mapping to Zoho CRM", STANDARD_HEADERS, affiliate_mapping_rows)

wb.save(EXCEL_PATH)
print("\n[SUCCESS] Successfully added all Teamspace modules to:", EXCEL_PATH)
print("Total sheets now in v001:", len(wb.sheetnames))
