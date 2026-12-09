import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import sys

sys.path.append(r'c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION')
from zoho_crm_client import ZohoCRMClient

client = ZohoCRMClient()

print("Fetching live fields...")
live_fields = {}
for mod in ['Accounts', 'Contacts', 'Vendors', 'Products', 'Invoices', 'Deals']:
    res = client.request('GET', f'settings/fields?module={mod}')
    fields = res.json().get('fields', [])
    apis = {f.get('api_name', '').lower().replace('_', '').replace(' ', ''): f for f in fields}
    lbls = {f.get('field_label', '').lower().replace('_', '').replace(' ', ''): f for f in fields}
    live_fields[mod] = {
        'total': len(fields),
        'custom': sum(1 for f in fields if f.get('custom_field')),
        'apis': apis,
        'lbls': lbls
    }

wb_v9 = openpyxl.load_workbook(r'c:\Users\aswin\OneDrive\Desktop\ODBC\new netsuite  excel V9.xlsx', data_only=True)

modules_config = [
    ('Accounts', 'Customers to Accounts', 4, 5, 6, 7),
    ('Contacts', 'Contacts Mapping', 3, 4, 5, 6),
    ('Vendors', 'Vendors Mapping', 3, 4, 5, 6),
    ('Products', 'Items to Products', 3, 5, 6, 7),
    ('Invoices', 'Transactions to Invoices', 3, 4, 5, 6),
    ('Deals', 'Meeting Sites (CRM Deals)', 3, 4, 5, 6)
]

summary_stats = []
fields_by_module_to_create = {}
fields_excluded_all = []

for mod, sname, lbl_col, api_col, type_col, stat_col in modules_config:
    ws = wb_v9[sname]
    total_ns = 0
    client_excluded = []
    already_live = []
    to_create_needed = []
    
    for r in range(5, ws.max_row + 1):
        ns_id = str(ws.cell(row=r, column=1).value or '').strip()
        ns_name = str(ws.cell(row=r, column=2).value or '').strip()
        lbl = str(ws.cell(row=r, column=lbl_col).value or '').strip()
        api = str(ws.cell(row=r, column=api_col).value or '').strip()
        ftype = str(ws.cell(row=r, column=type_col).value or '').strip()
        stat = str(ws.cell(row=r, column=stat_col).value or '').strip()
        
        all_cells = [str(ws.cell(row=r, column=c).value or '').strip() for c in range(1, ws.max_column+1)]
        row_str = ' | '.join(all_cells).lower()
        
        if not ns_id and not ns_name:
            continue
        total_ns += 1
        
        # Check explicit client exclusion phrases
        is_client_del = False
        reason = ""
        for phrase in [
            'not bringing over to zoho',
            'i deleted this field in ns',
            'field not needed - no data to migrate',
            'no - not bringing over',
            'ignore / system reference only',
            'cc processor - do we need for transaction history'
        ]:
            if phrase in row_str:
                is_client_del = True
                reason = phrase
                break
                
        if is_client_del:
            client_excluded.append((ns_id, ns_name, reason))
            fields_excluded_all.append((mod, ns_id, ns_name, reason))
            continue
            
        # Check if already live in Zoho CRM
        cands = [
            api.lower().replace('_', '').replace(' ', ''),
            lbl.lower().replace('_', '').replace(' ', ''),
            ns_name.lower().replace('_', '').replace(' ', ''),
            ns_id.lower().replace('_', '').replace(' ', '')
        ]
        matched = False
        for c in cands:
            if c and (c in live_fields[mod]['apis'] or c in live_fields[mod]['lbls']):
                matched = True
                break
                
        if matched or stat.lower() == 'mapped':
            already_live.append((ns_id, ns_name, lbl, api))
        else:
            to_create_needed.append({
                'row': r,
                'ns_id': ns_id,
                'ns_name': ns_name,
                'lbl': lbl if lbl and lbl != 'None' else ns_name,
                'ftype': ftype if ftype and ftype != 'None' else 'Single Line Text',
                'stat': stat
            })
            
    custom_curr = live_fields[mod]['custom']
    needed_count = len(to_create_needed)
    projected = custom_curr + needed_count
    standard_cap = 300
    deficit = projected - standard_cap if projected > standard_cap else 0
    
    fields_by_module_to_create[mod] = to_create_needed
    
    justification = ""
    if mod == "Products":
        justification = f"CRITICAL DEFICIT (+{deficit} fields over cap). Products tracks extensive medical seminar curriculum, audio/visual logistics, publishing pipelines, faculty pay, and pricing schedules."
    elif mod == "Deals":
        justification = f"CAPACITY SHORTFALL (+{deficit} fields over cap). Meeting Sites holds complete event venue contracts, meeting space specs, lodging room blocks, and hotel banquet agreements."
    elif mod == "Accounts":
        justification = "High custom field utilization (255/300). Multi-Select Lookups and Picklists already at maximum capacity for therapist accreditations and satellite tags."
    elif mod == "Invoices":
        justification = "Nearing cap (273/300). NetSuite billing transactions track multi-line course enrollments, book royalty deductions, and tax lines."
    elif mod == "Vendors":
        justification = "Comfortably within standard cap (160/300). 7 Shipping and classification fields successfully created today."
    else:
        justification = "Comfortably within limits (57/300)."
        
    summary_stats.append([
        mod,
        total_ns,
        len(client_excluded),
        len(already_live),
        needed_count,
        custom_curr,
        projected,
        standard_cap,
        deficit,
        justification
    ])

print("Summary compiled successfully!")

# Build Excel
out_wb = openpyxl.Workbook()

# Sheet 1: Executive Quota Summary
ws1 = out_wb.active
ws1.title = "Quota Deficit & Capacity Plan"
ws1.views.sheetView[0].showGridLines = True

ws1["A1"] = "IAHE NetSuite to Zoho CRM Enterprise Migration"
ws1["A1"].font = Font(name="Calibri", size=14, bold=True, color="1F497D")
ws1["A2"] = "Complete Custom Field Quota Audit, Deficit Analysis & Capacity Increase Request"
ws1["A2"].font = Font(name="Calibri", size=10, italic=True, color="595959")

headers1 = [
    "Module Name",
    "NetSuite Total Fields",
    "Client Excluded / Deleted",
    "Already Live in Zoho",
    "New Fields To Create",
    "Current Custom Fields",
    "Projected Total Custom",
    "Standard Cap",
    "Quota Deficit (Over Cap)",
    "Business Justification & Impact for Zoho Support"
]
ws1.append([]) # Row 3
ws1.append(headers1) # Row 4

header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
thin_border = Border(
    left=Side(style='thin', color='D9D9D9'),
    right=Side(style='thin', color='D9D9D9'),
    top=Side(style='thin', color='D9D9D9'),
    bottom=Side(style='thin', color='D9D9D9')
)
red_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
red_font = Font(name="Calibri", size=11, bold=True, color="C00000")

for col_idx in range(1, len(headers1) + 1):
    c = ws1.cell(row=4, column=col_idx)
    c.fill = header_fill
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

for row in summary_stats:
    ws1.append(row)

for r in range(5, 5 + len(summary_stats)):
    deficit_val = ws1.cell(row=r, column=9).value
    for c in range(1, len(headers1) + 1):
        cell = ws1.cell(row=r, column=c)
        cell.font = Font(name="Calibri", size=10)
        cell.border = thin_border
        if c in [2, 3, 4, 5, 6, 7, 8, 9]:
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            
        if deficit_val and deficit_val > 0 and c == 9:
            cell.fill = red_fill
            cell.font = red_font

# Sheet 2: Products - 211 Fields To Create
ws2 = out_wb.create_sheet(title="Products - To Create (211)")
ws2.views.sheetView[0].showGridLines = True
ws2["A1"] = "Products Module (Seminars & Curriculum) - 211 Fields Requiring Creation"
ws2["A1"].font = Font(name="Calibri", size=12, bold=True, color="1F497D")

headers_detail = ["Module", "Row in Matrix", "NetSuite Field ID", "NetSuite Field Name", "Zoho Target Label", "Data Type", "Status in Matrix", "Required Action"]
ws2.append([])
ws2.append(headers_detail)

prod_header_fill = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")
for col_idx in range(1, len(headers_detail) + 1):
    c = ws2.cell(row=3, column=col_idx)
    c.fill = prod_header_fill
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

for f in fields_by_module_to_create['Products']:
    ws2.append([
        "Products",
        f['row'],
        f['ns_id'],
        f['ns_name'],
        f['lbl'],
        f['ftype'],
        f['stat'],
        "Request Quota Increase (Capacity: 500) & Create Field"
    ])

for r in range(4, ws2.max_row + 1):
    for c in range(1, len(headers_detail) + 1):
        cell = ws2.cell(row=r, column=c)
        cell.font = Font(name="Calibri", size=9)
        cell.border = thin_border
        if c in [1, 2, 6, 7]:
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="left", vertical="center")

# Sheet 3: Accounts & Vendors To Create
ws3 = out_wb.create_sheet(title="Accounts & Vendors - To Create")
ws3.views.sheetView[0].showGridLines = True
ws3["A1"] = "Accounts & Vendors - Remaining Fields Requiring Creation"
ws3["A1"].font = Font(name="Calibri", size=12, bold=True, color="1F497D")
ws3.append([])
ws3.append(headers_detail)

av_header_fill = PatternFill(start_color="375623", end_color="375623", fill_type="solid")
for col_idx in range(1, len(headers_detail) + 1):
    c = ws3.cell(row=3, column=col_idx)
    c.fill = av_header_fill
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

for mod in ['Accounts', 'Vendors', 'Contacts']:
    for f in fields_by_module_to_create[mod]:
        ws3.append([
            mod,
            f['row'],
            f['ns_id'],
            f['ns_name'],
            f['lbl'],
            f['ftype'],
            f['stat'],
            "Create in Zoho CRM"
        ])

for r in range(4, ws3.max_row + 1):
    for c in range(1, len(headers_detail) + 1):
        cell = ws3.cell(row=r, column=c)
        cell.font = Font(name="Calibri", size=9)
        cell.border = thin_border
        if c in [1, 2, 6, 7]:
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="left", vertical="center")

# Sheet 4: Invoices & Deals To Create
ws4 = out_wb.create_sheet(title="Invoices & Deals - To Create")
ws4.views.sheetView[0].showGridLines = True
ws4["A1"] = "Invoices & Deals (Meeting Sites) - Fields Requiring Creation"
ws4["A1"].font = Font(name="Calibri", size=12, bold=True, color="1F497D")
ws4.append([])
ws4.append(headers_detail)

id_header_fill = PatternFill(start_color="7030A0", end_color="7030A0", fill_type="solid")
for col_idx in range(1, len(headers_detail) + 1):
    c = ws4.cell(row=3, column=col_idx)
    c.fill = id_header_fill
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

for mod in ['Invoices', 'Deals']:
    for f in fields_by_module_to_create[mod]:
        ws4.append([
            mod,
            f['row'],
            f['ns_id'],
            f['ns_name'],
            f['lbl'],
            f['ftype'],
            f['stat'],
            "Create in Zoho CRM (Request Quota for Deals if needed)"
        ])

for r in range(4, ws4.max_row + 1):
    for c in range(1, len(headers_detail) + 1):
        cell = ws4.cell(row=r, column=c)
        cell.font = Font(name="Calibri", size=9)
        cell.border = thin_border
        if c in [1, 2, 6, 7]:
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="left", vertical="center")

# Sheet 5: Truly Excluded Fields (Client Deleted)
ws5 = out_wb.create_sheet(title="Client Excluded Fields")
ws5.views.sheetView[0].showGridLines = True
ws5["A1"] = "Fields Explicitly Excluded / Deleted by Client (Not Part of Creation Request)"
ws5["A1"].font = Font(name="Calibri", size=12, bold=True, color="595959")
headers_ex = ["Module", "NetSuite Field ID", "NetSuite Field Name", "Client Deletion Reason / Annotation", "Migration Action"]
ws5.append([])
ws5.append(headers_ex)

ex_header_fill = PatternFill(start_color="595959", end_color="595959", fill_type="solid")
for col_idx in range(1, len(headers_ex) + 1):
    c = ws5.cell(row=3, column=col_idx)
    c.fill = ex_header_fill
    c.font = header_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

for item in fields_excluded_all:
    ws5.append([
        item[0],
        item[1],
        item[2],
        item[3],
        "EXCLUDE from NetSuite Sync (Do NOT create in Zoho)"
    ])

for r in range(4, ws5.max_row + 1):
    for c in range(1, len(headers_ex) + 1):
        cell = ws5.cell(row=r, column=c)
        cell.font = Font(name="Calibri", size=9)
        cell.border = thin_border
        if c in [1, 5]:
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="left", vertical="center")

# Set Column Widths across all sheets
ws1.column_dimensions['A'].width = 16
ws1.column_dimensions['B'].width = 20
ws1.column_dimensions['C'].width = 22
ws1.column_dimensions['D'].width = 22
ws1.column_dimensions['E'].width = 22
ws1.column_dimensions['F'].width = 22
ws1.column_dimensions['G'].width = 22
ws1.column_dimensions['H'].width = 16
ws1.column_dimensions['I'].width = 24
ws1.column_dimensions['J'].width = 50

for ws in [ws2, ws3, ws4]:
    ws.column_dimensions['A'].width = 14
    ws.column_dimensions['B'].width = 14
    ws.column_dimensions['C'].width = 32
    ws.column_dimensions['D'].width = 30
    ws.column_dimensions['E'].width = 30
    ws.column_dimensions['F'].width = 20
    ws.column_dimensions['G'].width = 22
    ws.column_dimensions['H'].width = 40

ws5.column_dimensions['A'].width = 14
ws5.column_dimensions['B'].width = 32
ws5.column_dimensions['C'].width = 30
ws5.column_dimensions['D'].width = 36
ws5.column_dimensions['E'].width = 36

out_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\Zoho_CRM_Field_Deficit_And_Capacity_Analysis.xlsx'
out_wb.save(out_path)
print(f"Master Deficit & Capacity Analysis saved successfully at: {out_path}")

