import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import re

# Load source V9 workbook
v9_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\new netsuite  excel V9.xlsx'
wb_v9 = openpyxl.load_workbook(v9_path, data_only=True)

out_wb = openpyxl.Workbook()

# Typography & Styling (Crisp, clean, professional)
font_family = "Segoe UI"
title_font = Font(name=font_family, size=13, bold=True, color="1F497D")
subtitle_font = Font(name=font_family, size=9, italic=True, color="595959")
header_font = Font(name=font_family, size=10, bold=True, color="FFFFFF")
cell_font = Font(name=font_family, size=9)
bold_cell_font = Font(name=font_family, size=9, bold=True)

header_fill_navy = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
header_fill_blue = PatternFill(start_color="2E75B6", end_color="2E75B6", fill_type="solid")
header_fill_teal = PatternFill(start_color="008080", end_color="008080", fill_type="solid")
header_fill_green = PatternFill(start_color="2E7D32", end_color="2E7D32", fill_type="solid")
header_fill_purple = PatternFill(start_color="5E35B1", end_color="5E35B1", fill_type="solid")
alt_row_fill = PatternFill(start_color="F7F9FB", end_color="F7F9FB", fill_type="solid")
highlight_red_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
highlight_red_font = Font(name=font_family, size=9, bold=True, color="C00000")

thin_border = Border(
    left=Side(style='thin', color='E0E0E0'),
    right=Side(style='thin', color='E0E0E0'),
    top=Side(style='thin', color='E0E0E0'),
    bottom=Side(style='thin', color='E0E0E0')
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

def sanitize_label(ns_name, target_lbl):
    raw = target_lbl if target_lbl and target_lbl.lower() not in ['none', 'not present', ''] else ns_name
    cleaned = re.sub(r'\(tml added.*?\)', '', raw, flags=re.IGNORECASE)
    cleaned = re.sub(r'\(custom\)', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'tml added.*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'in table\s*-\s*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'in table', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'-\s*no\s*-\s*remove.*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'2 steps\s*-\s*', '', cleaned, flags=re.IGNORECASE)
    if 'related list' in cleaned.lower():
        cleaned = "Certified / Qualified Class Codes"
    cleaned = cleaned.replace('_', ' ').strip()
    return cleaned if cleaned else ns_name

def generate_api_name(label):
    clean = re.sub(r'[^a-zA-Z0-9\s]', '', label)
    parts = clean.split()
    api = '_'.join([p.capitalize() for p in parts[:5]])
    if not api:
        api = "Custom_Field"
    if api[0].isdigit():
        api = "Field_" + api
    return api

def infer_data_type(ns_id, ns_name, ftype, label):
    text = f"{ns_id} {ns_name} {ftype} {label}".lower()
    if 'date' in text or 'expire' in text or 'start' in text:
        return 'Date'
    elif 'multiselect' in text or 'multi-select' in text:
        return 'Multi-Select Picklist'
    elif 'picklist' in text or 'dropdown' in text:
        return 'Picklist'
    elif 'checkbox' in text or 'flag' in text or 'boolean' in text:
        return 'Checkbox'
    elif 'amount' in text or 'cost' in text or 'price' in text or 'rate' in text or 'fee' in text:
        return 'Currency'
    elif 'score' in text or 'percent' in text:
        return 'Decimal'
    elif 'quantity' in text or 'count' in text or 'number' in text or 'levels' in text:
        return 'Integer'
    elif 'url' in text or 'link' in text or 'website' in text:
        return 'URL'
    elif 'notes' in text or 'description' in text or 'memo' in text:
        return 'Multi-Line Text'
    else:
        return 'Single Line Text'

def infer_section(mod, label, ftype):
    lbl = label.lower()
    if mod == 'Products':
        if any(k in lbl for k in ['zoom', 'webinar', 'link', 'passcode']): return 'Virtual Classroom'
        if any(k in lbl for k in ['travel', 'flight', 'hotel', 'av', 'a/v', 'supplies', 'planner', 'city', 'staging']): return 'Seminar Operations & Logistics'
        if any(k in lbl for k in ['teacher', 'instructor', 'honorarium', 'per diem', 'compensated', 'payer']): return 'Faculty & Compensation'
        if any(k in lbl for k in ['ceu', 'cme', 'score', 'eval', 'accreditation', 'prerequisite', 'hours']): return 'Accreditation & CEU Quality'
        if any(k in lbl for k in ['pub', 'royalty', 'isbn', 'edition', 'author', 'manuscript', 'printer']): return 'Academic Publishing & Royalties'
        if any(k in lbl for k in ['core-pak', 'bundle', 'discount', 'early bird', 'tuition', 'fee']): return 'Course Packages & Pricing'
        return 'Course Specifications'
    elif mod == 'Deals':
        if any(k in lbl for k in ['contract', 'legal', 'cancellation', 'deadline', 'agreement']): return 'Venue Contracts & Legal'
        if any(k in lbl for k in ['room', 'square', 'tables', 'ballroom', 'breakout', 'space']): return 'Meeting Space & Table Specs'
        if any(k in lbl for k in ['sleeping', 'lodging', 'block', 'hotel', 'rate', 'cutoff']): return 'Sleeping Room Blocks'
        if any(k in lbl for k in ['food', 'beverage', 'catering', 'beo', 'banquet', 'coffee']): return 'Banquet & Catering (BEO)'
        if any(k in lbl for k in ['deposit', 'balance', 'due', 'wire', 'invoice', 'settlement']): return 'Financial Settlements'
        return 'Venue Operations'
    elif mod == 'Accounts':
        if any(k in lbl for k in ['cert', 'assist', 'teach', 'modality', 'apprentice']): return 'Clinical Accreditations'
        if any(k in lbl for k in ['satellite', 'sponsor', 'affiliate']): return 'International Satellite & Sponsor'
        if any(k in lbl for k in ['language', 'email', 'phone', 'website']): return 'Communication & Languages'
        if any(k in lbl for k in ['credit', 'resale', 'tax', 'price', '3rd party']): return 'Billing & Accounting'
        return 'Practitioner Profile'
    elif mod == 'Vendors':
        if 'shipping' in lbl: return 'Shipping Address Information'
        if any(k in lbl for k in ['type', 'salutation', 'association']): return 'Vendor Classification'
        return 'Vendor Profile & Payment'
    elif mod == 'Invoices':
        if any(k in lbl for k in ['tax', 'vat', 'discount', 'fee', 'charge']): return 'Tax & Billing Line Adjustments'
        if any(k in lbl for k in ['shipping', 'carrier', 'tracking', 'address']): return 'Order Fulfillment & Shipping'
        return 'Invoice Transaction Details'
    else:
        return 'General Details'

# Master configuration
modules_info = [
    ('Products', 'Items to Products', 3, 5, 6, 7, header_fill_blue, "Seminars, curriculum, course operations, faculty payroll, and academic publishing pipeline"),
    ('Deals', 'Meeting Sites (CRM Deals)', 3, 4, 5, 6, header_fill_purple, "Seminar hotel property contracts, banquet event orders, room blocks, and lab table staging"),
    ('Accounts', 'Customers to Accounts', 4, 5, 6, 7, header_fill_teal, "Healthcare practitioners, clinical modality accreditations, teaching levels, and satellite networks"),
    ('Vendors', 'Vendors Mapping', 3, 4, 5, 6, header_fill_green, "Faculty instructors, course facility venues, supply distributors, and shipping profiles"),
    ('Invoices', 'Transactions to Invoices', 3, 4, 5, 6, header_fill_navy, "Continuing education course tuitions, textbook orders, VAT tax splits, and accounting lines"),
    ('Contacts', 'Contacts Mapping', 3, 4, 5, 6, header_fill_blue, "Direct contact communication preferences, staff roles, and clinician associations")
]

# Track data per module
all_module_fields = {}
summary_counts = {}

for mod, sname, lbl_col, api_col, type_col, stat_col, h_fill, purpose_desc in modules_info:
    ws = wb_v9[sname]
    field_list = []
    
    for r in range(5, ws.max_row + 1):
        ns_id = str(ws.cell(row=r, column=1).value or '').strip()
        ns_name = str(ws.cell(row=r, column=2).value or '').strip()
        target_lbl = str(ws.cell(row=r, column=lbl_col).value or '').strip()
        api = str(ws.cell(row=r, column=api_col).value or '').strip()
        ftype = str(ws.cell(row=r, column=type_col).value or '').strip()
        stat = str(ws.cell(row=r, column=stat_col).value or '').strip()
        
        all_cells = [str(ws.cell(row=r, column=c).value or '').strip() for c in range(1, ws.max_column+1)]
        row_str = ' | '.join(all_cells).lower()
        
        if not ns_id and not ns_name:
            continue
            
        # Check explicit exclusions
        if any(p in row_str for p in [
            'not bringing over to zoho', 'i deleted this field in ns', 'field not needed - no data to migrate',
            'no - not bringing over', 'ignore / system reference only', 'cc processor - do we need for transaction history',
            'remove mapping'
        ]):
            continue
            
        # Include if stat != 'mapped' (needs creation)
        if stat.lower() != 'mapped':
            clean_lbl = sanitize_label(ns_name, target_lbl)
            clean_api = generate_api_name(clean_lbl)
            clean_type = infer_data_type(ns_id, ns_name, ftype, clean_lbl)
            clean_sec = infer_section(mod, clean_lbl, clean_type)
            justification = f"Required for NetSuite {mod} migration. Maps operational attribute '{ns_name}'."
            
            field_list.append({
                'ns_id': ns_id,
                'ns_name': ns_name,
                'zoho_label': clean_lbl,
                'api_name': clean_api,
                'data_type': clean_type,
                'section': clean_sec,
                'justification': justification
            })
            
    all_module_fields[mod] = field_list
    summary_counts[mod] = len(field_list)

# ==========================================
# SHEET 1: Quota Increase Summary
# ==========================================
ws1 = out_wb.active
ws1.title = "Quota Increase Summary"
ws1.views.sheetView[0].showGridLines = True

ws1["A1"] = "IAHE Enterprise NetSuite to Zoho CRM Migration"
ws1["A1"].font = title_font
ws1["A2"] = "Complete Custom Field Quota Increase & Multi-Select Capacity Request for Zoho Support"
ws1["A2"].font = subtitle_font

headers_summary = [
    "Module Name",
    "Current Custom Fields",
    "Current Quota Cap",
    "New Fields Needed",
    "Projected Total Fields",
    "Requested Quota Cap",
    "Multi-Select Quota Needed",
    "Business Justification & Operational Impact"
]

ws1.append([]) # Row 3
ws1.append(headers_summary) # Row 4

summary_table = [
    [
        "Products (Seminars & Curriculum)",
        272,
        300,
        summary_counts['Products'],
        272 + summary_counts['Products'],
        550,
        "Multi-Select Picklists: 25",
        "Tracks accredited clinical seminars globally: virtual webinar links, faculty compensation, A/V staging, CEU accreditation metrics, and multi-step textbook publishing pipelines."
    ],
    [
        "Deals (Meeting Sites & Venues)",
        91,
        300,
        summary_counts['Deals'],
        91 + summary_counts['Deals'],
        400,
        "Standard Multi-Select",
        "Manages nationwide seminar hotel property contracts, room blocks, banquet catering orders (BEO), lab table capacities, and cancellation cutoff dates."
    ],
    [
        "Accounts (Peoples & Clients)",
        223,
        300,
        summary_counts['Accounts'],
        223 + summary_counts['Accounts'],
        350,
        "Multi-Select Picklists: 30; Lookups: 15",
        "Clinical practitioner therapists hold multiple modality accreditations, teaching levels, and international satellite network ties. Multi-select capacity is critical."
    ],
    [
        "Invoices (Billing & Orders)",
        46,
        300,
        summary_counts['Invoices'],
        46 + summary_counts['Invoices'],
        300,
        "Standard Quota Sufficient",
        "NetSuite billing transactions map course tuitions, textbook orders, student discounts, and international VAT lines. Fits within standard 300 quota."
    ],
    [
        "Vendors (Faculty & Suppliers)",
        123,
        300,
        summary_counts['Vendors'],
        123 + summary_counts['Vendors'],
        300,
        "Standard Quota Sufficient",
        "Faculty instructors, facility landlords, and course supply distributors with full shipping address parity with Accounts. Fits within standard 300 quota."
    ],
    [
        "Contacts",
        54,
        300,
        summary_counts['Contacts'],
        54 + summary_counts['Contacts'],
        100,
        "Standard Quota Sufficient",
        "Staff coordinators, educational liaisons, and attendee direct communication profiles. Fits comfortably within limits."
    ]
]

for row in summary_table:
    ws1.append(row)

for col_idx in range(1, len(headers_summary) + 1):
    c = ws1.cell(row=4, column=col_idx)
    c.fill = header_fill_navy
    c.font = header_font
    c.alignment = center_align
    c.border = header_border

for r in range(5, 5 + len(summary_table)):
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
            
    req_cap = ws1.cell(row=r, column=6).value
    curr_cap = ws1.cell(row=r, column=3).value
    if req_cap > curr_cap:
        ws1.cell(row=r, column=6).fill = highlight_red_fill
        ws1.cell(row=r, column=6).font = highlight_red_font

ws1.column_dimensions['A'].width = 30
ws1.column_dimensions['B'].width = 22
ws1.column_dimensions['C'].width = 18
ws1.column_dimensions['D'].width = 20
ws1.column_dimensions['E'].width = 22
ws1.column_dimensions['F'].width = 22
ws1.column_dimensions['G'].width = 34
ws1.column_dimensions['H'].width = 52


# ==========================================
# DETAIL SHEETS (One per module with ALL fields)
# ==========================================
detail_headers = [
    "S.No",
    "NetSuite Field ID",
    "NetSuite Field Name",
    "Proposed Zoho Field Label",
    "Proposed API Name",
    "Data Type",
    "Functional Section / Block",
    "Business Justification & Operational Requirement"
]

for mod, sname, lbl_col, api_col, type_col, stat_col, h_fill, purpose_desc in modules_info:
    fields = all_module_fields[mod]
    sheet_title = f"{mod} Fields ({len(fields)})"
    ws = out_wb.create_sheet(title=sheet_title)
    ws.views.sheetView[0].showGridLines = True
    
    ws["A1"] = f"{mod} Module - Complete Required Field Specifications ({len(fields)} Fields)"
    ws["A1"].font = title_font
    ws["A2"] = purpose_desc
    ws["A2"].font = subtitle_font
    
    ws.append([]) # Row 3
    ws.append(detail_headers) # Row 4
    
    for col_idx in range(1, len(detail_headers) + 1):
        c = ws.cell(row=4, column=col_idx)
        c.fill = h_fill
        c.font = header_font
        c.alignment = center_align
        c.border = header_border
        
    for idx, f in enumerate(fields, 1):
        ws.append([
            idx,
            f['ns_id'],
            f['ns_name'],
            f['zoho_label'],
            f['api_name'],
            f['data_type'],
            f['section'],
            f['justification']
        ])
        
    for r in range(5, 5 + len(fields)):
        fill = alt_row_fill if r % 2 == 1 else PatternFill(fill_type=None)
        for c in range(1, len(detail_headers) + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = cell_font
            cell.border = thin_border
            if c in [1, 6]:
                cell.alignment = center_align
            elif c in [2, 3, 5]:
                cell.alignment = left_align
            elif c == 4:
                cell.alignment = left_align
                cell.font = bold_cell_font
            else:
                cell.alignment = left_wrap
            if fill.fill_type:
                cell.fill = fill
                
    ws.column_dimensions['A'].width = 8
    ws.column_dimensions['B'].width = 30
    ws.column_dimensions['C'].width = 28
    ws.column_dimensions['D'].width = 32
    ws.column_dimensions['E'].width = 28
    ws.column_dimensions['F'].width = 20
    ws.column_dimensions['G'].width = 26
    ws.column_dimensions['H'].width = 46

final_out_path = r'c:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\Zoho_Support_Field_Quota_Request.xlsx'
out_wb.save(final_out_path)
print(f"Master Zoho Support Request Workbook successfully created at: {final_out_path}")
print("Sheet summary:")
for mod in all_module_fields:
    print(f"  {mod}: {len(all_module_fields[mod])} fields written")

