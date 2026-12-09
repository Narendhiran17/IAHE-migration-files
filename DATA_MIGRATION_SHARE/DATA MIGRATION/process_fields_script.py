import os
import sys
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.path.append(r'c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION')
from zoho_crm_client import ZohoCRMClient

client = ZohoCRMClient()

print("Fetching live Zoho CRM fields...")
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
        # Also strip spaces and underscores
        clean_api = api.replace('_', '').replace(' ', '')
        clean_lbl = lbl.replace('_', '').replace(' ', '')
        live_fields_lookup[mod][clean_api] = f
        live_fields_lookup[mod][clean_lbl] = f

print("Loaded live CRM fields:")
for mod in live_fields_raw:
    print(f"  {mod}: {len(live_fields_raw[mod])} fields")

# Load V9 Excel
v9_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\new netsuite  excel V9.xlsx'
wb_v9 = openpyxl.load_workbook(v9_path, data_only=True)

modules_config = [
    ('Accounts', 'Customers to Accounts', 4, 5, 6, 7),
    ('Contacts', 'Contacts Mapping', 3, 4, 5, 6),
    ('Vendors', 'Vendors Mapping', 3, 4, 5, 6),
    ('Products', 'Items to Products', 3, 5, 6, 7)
]

# Separate containers
to_delete_in_crm = []      # Fields marked IGNORE/DELETE that actually exist in Zoho CRM
to_ignore_ns = []          # Fields marked IGNORE/DELETE in NS only
fields_to_update = []      # Fields that need rename or type/options change
fields_to_create = []      # Fields needed / TML added

for mod, sheet, lbl_col, api_col, type_col, stat_col in modules_config:
    ws = wb_v9[sheet]
    for r in range(5, ws.max_row + 1):
        ns_id = str(ws.cell(row=r, column=1).value or '').strip()
        ns_name = str(ws.cell(row=r, column=2).value or '').strip()
        lbl = str(ws.cell(row=r, column=lbl_col).value or '').strip()
        api = str(ws.cell(row=r, column=api_col).value or '').strip()
        ftype = str(ws.cell(row=r, column=type_col).value or '').strip()
        stat = str(ws.cell(row=r, column=stat_col).value or '').strip()
        
        # Check col 3, 4, 7, 8 for comments
        extra_comments = []
        for c in range(1, ws.max_column + 1):
            val = str(ws.cell(row=r, column=c).value or '').strip()
            if any(k in val.lower() for k in ['tml', 'ignore', 'not bringing', 'i deleted', 'changed', 'needs to be', 'in table']):
                extra_comments.append(val)
        comm_text = ' | '.join(list(dict.fromkeys(extra_comments)))

        if not ns_id and not ns_name:
            continue
            
        full_row_text = f"{ns_id} | {ns_name} | {lbl} | {api} | {ftype} | {stat} | {comm_text}".lower()
        
        # 1. Check if DELETE / IGNORE
        if any(k in full_row_text for k in ['not bringing over', 'i deleted', 'ignore', 'field not needed']):
            # Check if it exists in Live Zoho CRM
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
                    'action': 'DELETE from Zoho CRM (Frees up quota!)' if matched_crm_field.get('custom_field') else 'Standard field - Cannot delete, just remove from Layout'
                })
            else:
                to_ignore_ns.append({
                    'module': mod,
                    'ns_id': ns_id,
                    'ns_name': ns_name,
                    'client_note': comm_text if comm_text else lbl,
                    'action': 'Do NOT migrate from NetSuite'
                })
                
        # 2. Check if UPDATE
        elif any(k in full_row_text for k in ['changed', 'rename', 'needs to be a text', 'options to match']):
            fields_to_update.append({
                'module': mod,
                'ns_id': ns_id,
                'ns_name': ns_name,
                'lbl': lbl,
                'api': api,
                'ftype': ftype,
                'comm_text': comm_text
            })
            
        # 3. Check if CREATE / TML Added / Custom Field Needed
        elif any(k in full_row_text for k in ['tml added', 'missing in zoho crm', 'custom field needed']):
            fields_to_create.append({
                'module': mod,
                'ns_id': ns_id,
                'ns_name': ns_name,
                'lbl': lbl,
                'api': api,
                'ftype': ftype,
                'comm_text': comm_text
            })

print(f"\n--- Analysis Results ---")
print(f"Fields in Zoho CRM to DELETE / REMOVE: {len(to_delete_in_crm)}")
print(f"NetSuite fields to IGNORE (not in CRM): {len(to_ignore_ns)}")
print(f"Fields to UPDATE: {len(fields_to_update)}")
print(f"Fields to CREATE / Check: {len(fields_to_create)}")

# Create Excel File for Deletion
out_wb = openpyxl.Workbook()
ws_crm_del = out_wb.active
ws_crm_del.title = "Delete in Zoho CRM (Frees Quota)"
ws_crm_del.views.sheetView[0].showGridLines = True

headers_del = [
    "Module",
    "Zoho Field Label",
    "Zoho API Name",
    "Data Type",
    "Is Custom Field?",
    "Zoho Field ID",
    "NetSuite Field ID",
    "NetSuite Field Name",
    "Client Note / Reason",
    "Recommended Action"
]
ws_crm_del.append(headers_del)

header_fill = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")
header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
thin_border = Border(
    left=Side(style='thin', color='D9D9D9'),
    right=Side(style='thin', color='D9D9D9'),
    top=Side(style='thin', color='D9D9D9'),
    bottom=Side(style='thin', color='D9D9D9')
)

for col_idx in range(1, len(headers_del) + 1):
    c = ws_crm_del.cell(row=1, column=col_idx)
    c.fill = header_fill
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center")

for item in to_delete_in_crm:
    ws_crm_del.append([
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

for row in range(2, ws_crm_del.max_row + 1):
    for col in range(1, len(headers_del) + 1):
        cell = ws_crm_del.cell(row=row, column=col)
        cell.font = Font(name="Calibri", size=10)
        cell.border = thin_border

for col in ws_crm_del.columns:
    max_len = max(len(str(cell.value or '')) for cell in col)
    col_letter = get_column_letter(col[0].column)
    ws_crm_del.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

# Sheet 2: NetSuite Fields To Ignore
ws_ns_ign = out_wb.create_sheet(title="NetSuite Fields To Ignore")
ws_ns_ign.views.sheetView[0].showGridLines = True
headers_ns = ["Module", "NetSuite Field ID", "NetSuite Field Name", "Client Note / Instruction", "Action"]
ws_ns_ign.append(headers_ns)

header_fill_ns = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
for col_idx in range(1, len(headers_ns) + 1):
    c = ws_ns_ign.cell(row=1, column=col_idx)
    c.fill = header_fill_ns
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center")

for item in to_ignore_ns:
    ws_ns_ign.append([
        item['module'],
        item['ns_id'],
        item['ns_name'],
        item['client_note'],
        item['action']
    ])

for row in range(2, ws_ns_ign.max_row + 1):
    for col in range(1, len(headers_ns) + 1):
        cell = ws_ns_ign.cell(row=row, column=col)
        cell.font = Font(name="Calibri", size=10)
        cell.border = thin_border

for col in ws_ns_ign.columns:
    max_len = max(len(str(cell.value or '')) for cell in col)
    col_letter = get_column_letter(col[0].column)
    ws_ns_ign.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

del_excel_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\Zoho_Fields_To_Delete_And_Ignore.xlsx'
out_wb.save(del_excel_path)
print(f"Excel file created: {del_excel_path}")

