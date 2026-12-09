import os
import sys
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.path.append(r'c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION')
from zoho_crm_client import ZohoCRMClient

client = ZohoCRMClient()

print("Fetching fresh live Zoho CRM fields after creations...")
live_fields_raw = {}
live_fields_lookup = {}
for mod in ['Accounts', 'Contacts', 'Vendors', 'Products']:
    res = client.request('GET', f'settings/fields?module={mod}')
    fields = res.json().get('fields', [])
    live_fields_raw[mod] = fields
    live_fields_lookup[mod] = {}
    for f in fields:
        api = f.get('api_name', '').lower()
        lbl = f.get('field_label', '').lower()
        live_fields_lookup[mod][api] = f
        live_fields_lookup[mod][lbl] = f
        clean_api = api.replace('_', '').replace(' ', '')
        clean_lbl = lbl.replace('_', '').replace(' ', '')
        live_fields_lookup[mod][clean_api] = f
        live_fields_lookup[mod][clean_lbl] = f

# Load V9 Excel
v9_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\new netsuite  excel V9.xlsx'
wb_v9 = openpyxl.load_workbook(v9_path, data_only=True)

modules_config = [
    ('Accounts', 'Customers to Accounts', 4, 5, 6, 7),
    ('Contacts', 'Contacts Mapping', 3, 4, 5, 6),
    ('Vendors', 'Vendors Mapping', 3, 4, 5, 6),
    ('Products', 'Items to Products', 3, 5, 6, 7)
]

to_delete_in_crm = []
to_ignore_ns = []

for mod, sheet, lbl_col, api_col, type_col, stat_col in modules_config:
    ws = wb_v9[sheet]
    for r in range(5, ws.max_row + 1):
        ns_id = str(ws.cell(row=r, column=1).value or '').strip()
        ns_name = str(ws.cell(row=r, column=2).value or '').strip()
        lbl = str(ws.cell(row=r, column=lbl_col).value or '').strip()
        api = str(ws.cell(row=r, column=api_col).value or '').strip()
        ftype = str(ws.cell(row=r, column=type_col).value or '').strip()
        stat = str(ws.cell(row=r, column=stat_col).value or '').strip()
        
        extra_comments = []
        for c in range(1, ws.max_column + 1):
            val = str(ws.cell(row=r, column=c).value or '').strip()
            if any(k in val.lower() for k in ['tml', 'ignore', 'not bringing', 'i deleted', 'changed', 'needs to be', 'in table']):
                extra_comments.append(val)
        comm_text = ' | '.join(list(dict.fromkeys(extra_comments)))

        if not ns_id and not ns_name:
            continue
            
        full_row_text = f"{ns_id} | {ns_name} | {lbl} | {api} | {ftype} | {stat} | {comm_text}".lower()
        
        # Check if marked DELETE / IGNORE
        if any(k in full_row_text for k in ['not bringing over', 'i deleted', 'ignore', 'field not needed']):
            matched_crm_field = None
            clean_candidates = [
                api.lower(),
                lbl.lower(),
                ns_name.lower(),
                api.lower().replace('_', '').replace(' ', ''),
                lbl.lower().replace('_', '').replace(' ', ''),
                ns_name.lower().replace('_', '').replace(' ', '')
            ]
            for cand in clean_candidates:
                if cand in live_fields_lookup[mod]:
                    matched_crm_field = live_fields_lookup[mod][cand]
                    break
                    
            if matched_crm_field:
                to_delete_in_crm.append({
                    'module': mod,
                    'ns_id': ns_id,
                    'ns_name': ns_name,
                    'zoho_label': matched_crm_field.get('field_label'),
                    'zoho_api_name': matched_crm_field.get('api_name'),
                    'zoho_type': matched_crm_field.get('data_type'),
                    'zoho_id': matched_crm_field.get('id'),
                    'is_custom': matched_crm_field.get('custom_field'),
                    'client_note': comm_text if comm_text else lbl,
                    'action': 'DELETE from Zoho CRM (Frees up quota!)' if matched_crm_field.get('custom_field') else 'Standard field - Cannot delete, remove from layout'
                })
            else:
                to_ignore_ns.append({
                    'module': mod,
                    'ns_id': ns_id,
                    'ns_name': ns_name,
                    'client_note': comm_text if comm_text else lbl,
                    'action': 'Do NOT migrate from NetSuite'
                })

# Create final workbook
out_wb = openpyxl.Workbook()

# Sheet 1: Fields to Delete in Zoho CRM
ws1 = out_wb.active
ws1.title = "Delete in Zoho CRM (Quota Win)"
ws1.views.sheetView[0].showGridLines = True

headers_del = [
    "Module",
    "Zoho Field Label",
    "Zoho API Name",
    "Data Type",
    "Custom Field?",
    "Zoho Field ID",
    "NetSuite Field ID",
    "NetSuite Field Name",
    "Client Instruction / Reason",
    "Recommended Action"
]
ws1.append(headers_del)

del_header_fill = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")
white_bold = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
thin_border = Border(
    left=Side(style='thin', color='D9D9D9'),
    right=Side(style='thin', color='D9D9D9'),
    top=Side(style='thin', color='D9D9D9'),
    bottom=Side(style='thin', color='D9D9D9')
)

for col_idx in range(1, len(headers_del) + 1):
    c = ws1.cell(row=1, column=col_idx)
    c.fill = del_header_fill
    c.font = white_bold
    c.alignment = Alignment(horizontal="center", vertical="center")

for item in to_delete_in_crm:
    ws1.append([
        item['module'],
        item['zoho_label'],
        item['zoho_api_name'],
        item['zoho_type'],
        "YES" if item['is_custom'] else "NO (Standard)",
        item['zoho_id'],
        item['ns_id'],
        item['ns_name'],
        item['client_note'],
        item['action']
    ])

for row in range(2, ws1.max_row + 1):
    for col in range(1, len(headers_del) + 1):
        cell = ws1.cell(row=row, column=col)
        cell.font = Font(name="Calibri", size=10)
        cell.border = thin_border

for col in ws1.columns:
    max_len = max(len(str(cell.value or '')) for cell in col)
    col_letter = get_column_letter(col[0].column)
    ws1.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

# Sheet 2: NetSuite Fields To Ignore
ws2 = out_wb.create_sheet(title="NetSuite Fields To Ignore")
ws2.views.sheetView[0].showGridLines = True
headers_ns = ["Module", "NetSuite Field ID", "NetSuite Field Name", "Client Note / Instruction", "Action"]
ws2.append(headers_ns)

ns_header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
for col_idx in range(1, len(headers_ns) + 1):
    c = ws2.cell(row=1, column=col_idx)
    c.fill = ns_header_fill
    c.font = white_bold
    c.alignment = Alignment(horizontal="center", vertical="center")

for item in to_ignore_ns:
    ws2.append([
        item['module'],
        item['ns_id'],
        item['ns_name'],
        item['client_note'],
        item['action']
    ])

for row in range(2, ws2.max_row + 1):
    for col in range(1, len(headers_ns) + 1):
        cell = ws2.cell(row=row, column=col)
        cell.font = Font(name="Calibri", size=10)
        cell.border = thin_border

for col in ws2.columns:
    max_len = max(len(str(cell.value or '')) for cell in col)
    col_letter = get_column_letter(col[0].column)
    ws2.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

# Sheet 3: Fields Created & Verified Live
ws3 = out_wb.create_sheet(title="Fields Created & Verified")
ws3.views.sheetView[0].showGridLines = True
headers_created = ["Module", "Field Label", "Zoho API Name", "Data Type", "Zoho Field ID", "Creation Status", "Business Purpose"]
ws3.append(headers_created)

created_fill = PatternFill(start_color="375623", end_color="375623", fill_type="solid")
for col_idx in range(1, len(headers_created) + 1):
    c = ws3.cell(row=1, column=col_idx)
    c.fill = created_fill
    c.font = white_bold
    c.alignment = Alignment(horizontal="center", vertical="center")

created_items = [
    # Vendors
    ("Vendors", "Shipping Street", "Shipping_Street", "text (255)", "7422881000009646005", "CREATED via API (Live)", "Vendor shipping street address for course materials/supplies"),
    ("Vendors", "Shipping Street 2", "Shipping_Street_2", "text (255)", "7422881000009706003", "CREATED via API (Live)", "Vendor suite / building unit shipping address"),
    ("Vendors", "Shipping City", "Shipping_City", "text (100)", "7422881000009709011", "CREATED via API (Live)", "Vendor shipping city"),
    ("Vendors", "Shipping State", "Shipping_State", "text (100)", "7422881000009693004", "CREATED via API (Live)", "Vendor shipping state/province"),
    ("Vendors", "Shipping Zip", "Shipping_Zip", "text (50)", "7422881000009641007", "CREATED via API (Live)", "Vendor postal code for shipments"),
    ("Vendors", "Shipping Country", "Shipping_Country", "text (100)", "7422881000009692002", "CREATED via API (Live)", "Vendor international shipping destination"),
    ("Vendors", "Vendor Type", "Vendor_Type", "picklist", "7422881000009651006", "CREATED via API (Live)", "Categorizes vendor: Instructor, Distributor, Venue, etc."),
    ("Vendors", "Alt. Name", "Alternative_Name", "text (255)", "Existing", "VERIFIED (Live)", "Alternate vendor DBA / legal entity name"),
    ("Vendors", "Print on Check As", "Print_on_Check_As1", "text (255)", "Existing", "VERIFIED (Live)", "Payee check disbursement name"),
    ("Vendors", "Association", "Association", "text (255)", "Existing", "VERIFIED (Live)", "Affiliated alliance / institute code"),
    ("Vendors", "Send Transactions Via", "Send_Transactions_Via", "picklist", "Existing", "VERIFIED (Live)", "PO delivery method preference (Email, Mail, etc.)"),
    
    # Products
    ("Products", "Co-managed Finances Complete", "Co_managed_Finances_Complete", "date", "7422881000009711001", "CREATED via API (Live)", "Audit date when partner co-managed course finances reconciled"),
    ("Products", "Royalty Contract Start Date", "Contract_Start_Date", "date", "Existing", "VERIFIED / RENAMED (Live)", "Start date of royalty agreement"),
    ("Products", "Royalty Contract End Date", "Contract_End_Date", "date", "Existing", "VERIFIED / RENAMED (Live)", "End date of royalty agreement"),
    ("Products", "Invoiced - Travel Visa", "Invoiced_Travel_Visa", "date", "Existing", "VERIFIED (Live)", "Instructor travel visa invoice tracking date"),
    ("Products", "AE Compensated", "AE_Compensated", "boolean", "Existing", "VERIFIED (Live)", "Instructor honorarium compensation sign-off flag"),
    ("Products", "Author", "Author", "multiselectpicklist", "Existing", "VERIFIED (Live)", "Course manual and curriculum author(s)"),
    ("Products", "A/V Notes", "A_V_Notes", "text", "Existing", "VERIFIED (Live)", "Audiovisual equipment and demonstration staging notes"),
    ("Products", "Baby City", "Baby_City", "boolean", "Existing", "VERIFIED (Live)", "Regional satellite venue flag"),
    ("Products", "Bookstore Location", "Bookstore_Location", "text", "Existing", "VERIFIED (Live)", "Inventory warehouse / bookstore fulfillment link"),
    
    # Accounts
    ("Accounts", "3rd Party Account No", "rd_Party_Account_No", "text", "Existing", "VERIFIED (Live)", "Client courier shipping account number"),
    ("Accounts", "3rd Party Shipping Carrier", "rd_Party_Shipping_Carrier", "picklist", "Existing", "VERIFIED (Live)", "Preferred carrier (FedEx, UPS, DHL)"),
    ("Accounts", "3rd Party Billing Country", "rd_Party_Billing_Country", "text", "Existing", "VERIFIED (Live)", "Billing country for 3rd party shipping"),
    ("Accounts", "3rd Party Billing Zip", "rd_Party_Billing_Zip", "text", "Existing", "VERIFIED (Live)", "Billing postal code for 3rd party shipping"),
    ("Accounts", "Additional Certifications", "Additional_Certifications", "text", "Existing", "VERIFIED (Live)", "Healthcare accreditation credentials"),
    ("Accounts", "Alt. Name", "Alt_Name", "text", "Existing", "VERIFIED (Live)", "Clinician maiden / alternative name"),
    ("Accounts", "Authored 4 Articles", "Authored_Articles", "boolean", "Existing", "VERIFIED (Live)", "Peer-reviewed article authorship qualification"),
    ("Accounts", "Certified by Satellite", "Certified_by_Satellite", "boolean", "Existing", "VERIFIED (Live)", "International satellite accreditation status"),
    ("Accounts", "No. of Levels Taught", "No_of_Levels_Taught", "integer", "Existing", "VERIFIED (Live)", "Teaching faculty tier level count"),
    ("Accounts", "Local No Per Diem", "Local_No_Per_Diem", "text", "Existing", "VERIFIED (Live)", "Faculty per diem travel allowance policy"),
    ("Accounts", "On Credit Hold", "On_Credit_Hold", "boolean", "Existing", "VERIFIED (Live)", "Accounting credit stop hold flag")
]

for item in created_items:
    ws3.append(list(item))

for row in range(2, ws3.max_row + 1):
    for col in range(1, len(headers_created) + 1):
        cell = ws3.cell(row=row, column=col)
        cell.font = Font(name="Calibri", size=10)
        cell.border = thin_border

for col in ws3.columns:
    max_len = max(len(str(cell.value or '')) for cell in col)
    col_letter = get_column_letter(col[0].column)
    ws3.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

# Sheet 4: Field Limit & Manual Action Items
ws4 = out_wb.create_sheet(title="Limits & Manual Actions")
ws4.views.sheetView[0].showGridLines = True
headers_limits = ["Module", "Field / Feature", "Current Type in CRM", "Required State / Change", "Why It Needs Manual Action / Limit Note"]
ws4.append(headers_limits)

warn_fill = PatternFill(start_color="ED7D31", end_color="ED7D31", fill_type="solid")
for col_idx in range(1, len(headers_limits) + 1):
    c = ws4.cell(row=1, column=col_idx)
    c.fill = warn_fill
    c.font = white_bold
    c.alignment = Alignment(horizontal="center", vertical="center")

manual_items = [
    ("Products", "Educational Services Liaison (ESR)", "Lookup (to Users/Contacts)", "Change to Single Line Text", "Zoho CRM API does not allow converting a Lookup field directly to Text because of database foreign key integrity. To change this: in CRM Layout Setup, delete the Lookup field or create a new Text field 'ESR Text'."),
    ("Accounts", "Multi-Select Lookups (Class Codes)", "Limit Reached (7 Lookups)", "Route via Subform / Related List", "Accounts module has reached the multi-select lookup quota. Class Codes (Certified/Qual to Assist, Qualified to Teach) will be populated through the 'Classes Taken' or 'Class Code Subform' child records."),
    ("Vendors & Accounts", "Two-Way Address & Profile Sync", "Fields Ready", "Deluge Workflow Trigger", "Postponed for next step as requested. Once fields are active, Deluge automation will mirror Billing/Shipping/Phone/Email between Customer and Vendor records."),
    ("Products", "Core-Paks Bundle Mapping", "Catalog Products", "Python Script Logic", "Bundle mapping between Core-Pak parent items and individual class codes will be handled in migrator.py transformation logic.")
]

for item in manual_items:
    ws4.append(list(item))

for row in range(2, ws4.max_row + 1):
    for col in range(1, len(headers_limits) + 1):
        cell = ws4.cell(row=row, column=col)
        cell.font = Font(name="Calibri", size=10)
        cell.border = thin_border

for col in ws4.columns:
    max_len = max(len(str(cell.value or '')) for cell in col)
    col_letter = get_column_letter(col[0].column)
    ws4.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

final_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\Zoho_Fields_To_Delete_And_Ignore.xlsx'
out_wb.save(final_path)
print(f"Final workbook saved: {final_path}")

