"""
Generates an Executive Decision Matrix & Data Flow Architecture Excel for Toni Lee / IAHE.
Clarifies:
1. Transaction Routing (Seminars -> Class Registrations, Products -> Sales Orders, Accounting -> Zoho Books)
2. Module Clarification (Invoices vs Class Registrations vs CustomModule5001)
3. Meeting Sites Scope (Excluded from migration)
4. Field Mapping Summary for Transactions
"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

wb = openpyxl.Workbook()
# Remove default sheet
wb.remove(wb.active)

# Color Palette
NAVY_HEADER = "1B365D"
STEEL_BLUE = "4A777A"
LIGHT_BLUE = "E8EEF5"
ACCENT_GREEN = "2E7D32"
LIGHT_GREEN = "E8F5E9"
ACCENT_AMBER = "D97706"
LIGHT_AMBER = "FEF3C7"
BORDER_GRAY = "CCCCCC"
WHITE = "FFFFFF"

def style_header(cell, text, bg_color=NAVY_HEADER, font_color=WHITE, size=11, bold=True):
    cell.value = text
    cell.font = Font(name="Segoe UI", size=size, bold=bold, color=font_color)
    cell.fill = PatternFill(start_color=bg_color, end_color=bg_color, fill_type="solid")
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

thin_border = Border(
    left=Side(style='thin', color=BORDER_GRAY),
    right=Side(style='thin', color=BORDER_GRAY),
    top=Side(style='thin', color=BORDER_GRAY),
    bottom=Side(style='thin', color=BORDER_GRAY)
)

# -------------------------------------------------------------
# SHEET 1: Executive Proposal & Architecture
# -------------------------------------------------------------
ws1 = wb.create_sheet(title="Transaction Architecture Plan")
ws1.views.sheetView[0].showGridLines = True

# Title Block
ws1.merge_cells("A1:G1")
ws1["A1"] = "IAHE NetSuite to Zoho CRM/Books Migration - Transaction Data Flow Architecture"
ws1["A1"].font = Font(name="Segoe UI", size=14, bold=True, color=WHITE)
ws1["A1"].fill = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type="solid")
ws1["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
ws1.row_dimensions[1].height = 36

# Subtitle / Purpose
ws1.merge_cells("A2:G2")
ws1["A2"] = "Executive Decision Framework: Resolving NetSuite Transactions to Zoho Class Registrations vs Sales Orders vs Zoho Books"
ws1["A2"].font = Font(name="Segoe UI", size=10, italic=True, color="555555")
ws1["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
ws1.row_dimensions[2].height = 20

# Section 1: Overview
ws1.cell(row=4, column=1, value="1. System Architecture & Module Disambiguation").font = Font(name="Segoe UI", size=12, bold=True, color=NAVY_HEADER)

headers_s1 = [
    ("A5", "Zoho System Component", 25),
    ("B5", "Backend API Name", 22),
    ("C5", "UI Display Label in CRM", 24),
    ("D5", "System Purpose & Content", 35),
    ("E5", "NetSuite Source Mapping", 30),
    ("F5", "Target Decision", 20),
]

for pos, text, width in headers_s1:
    cell = ws1[pos]
    style_header(cell, text, bg_color=STEEL_BLUE, font_color=WHITE, size=10, bold=True)
    ws1.column_dimensions[pos[0]].width = width
ws1.row_dimensions[5].height = 28

modules_data = [
    (
        "CRM Invoices Module",
        "Invoices",
        "Class Registrations",
        "Manages student seminar enrollments, prerequisite verifications, class dates, attendance, and CEU credits.",
        "NetSuite CustInvc & SalesOrd with Seminar Course items",
        "Class Registrations",
        LIGHT_GREEN
    ),
    (
        "CRM Sales Orders Module",
        "Sales_Orders",
        "Sales Orders",
        "Tracks merchandise purchases (books, study guides, DVDs, charts, therapy supplies, physical tools).",
        "NetSuite SalesOrd & CustInvc with Physical Product items",
        "Sales Orders",
        LIGHT_BLUE
    ),
    (
        "Zoho Finance Integration",
        "CustomModule5001",
        "Invoices (Zoho Finance)",
        "Automated financial ledger synced directly from Zoho Books, showing balances, payments, taxes, and accounting totals.",
        "All NetSuite Invoices (CustInvc) pushed via Zoho Books API",
        "Zoho Books Invoices",
        LIGHT_GREEN
    ),
    (
        "CRM Deals Module",
        "Deals",
        "Meeting Sites",
        "Venue contracts, meeting rooms, and seminar hotel locations.",
        "None (NetSuite has no Meeting Sites data)",
        "EXCLUDED (Manual)",
        LIGHT_AMBER
    ),
]

for r_idx, row in enumerate(modules_data, 6):
    ws1.row_dimensions[r_idx].height = 26
    for c_idx, val in enumerate(row[:6], 1):
        c = ws1.cell(row=r_idx, column=c_idx, value=val)
        c.font = Font(name="Segoe UI", size=9)
        c.border = thin_border
        c.alignment = Alignment(vertical="center", wrap_text=True)
        if c_idx == 6:
            c.font = Font(name="Segoe UI", size=9, bold=True)
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.fill = PatternFill(start_color=row[6], end_color=row[6], fill_type="solid")

# Section 2: Data Flow Matrix
ws1.cell(row=12, column=1, value="2. NetSuite Transaction Routing Logic (Automated Flow)").font = Font(name="Segoe UI", size=12, bold=True, color=NAVY_HEADER)

flow_headers = [
    ("A13", "Transaction Type", 20),
    ("B13", "Item Classification in NetSuite", 30),
    ("C13", "Target Zoho Module", 25),
    ("D13", "Target Location in CRM / Books", 35),
    ("E13", "Key Business Fields Preserved", 35),
    ("F13", "Business Benefit / Operational Impact", 35)
]

for pos, text, width in flow_headers:
    cell = ws1[pos]
    style_header(cell, text, bg_color=NAVY_HEADER, font_color=WHITE, size=10, bold=True)
ws1.row_dimensions[13].height = 28

routing_data = [
    (
        "Customer Invoice (CustInvc)",
        "Seminar / Course Curriculum\n(e.g., CS1, VM1, SER1)",
        "Class Registrations (Invoices)",
        "Customer Profile -> Class Registrations & Classes Taken Related Lists",
        "Class Code, Start Date, End Date, Location, Instructor, CEU Status, Registration Status",
        "Automated prerequisites and educational progression tracked seamlessly in CRM."
    ),
    (
        "Sales Order (SalesOrd)",
        "Physical Products / Publications\n(e.g., Study Guides, Books, Tools)",
        "Sales Orders",
        "Customer Profile -> Sales Orders Related List",
        "Item Name, Quantity, Rate, Total, Shipping Address, Order Status, Tracking",
        "Separates physical product fulfillment from educational seminar rosters."
    ),
    (
        "Mixed Invoice\n(Seminar + Books)",
        "Contains BOTH Seminar\nand Physical Product lines",
        "Class Registrations\n+ Zoho Books",
        "Split: Class details to Class Registrations; financial total to Zoho Books Invoice",
        "Class enrollment linked to student; full financial ledger balanced in Books",
        "Zero data loss: both educational record and accounting books remain 100% reconciled."
    ),
    (
        "Staff Activity Transaction",
        "Teaching Assistant / Instructor\nCompensation or Activity",
        "Staff Activities",
        "Account Profile -> Staff Activities Related List",
        "Certificate/CEU doc needed, Eval APPR Demo, Staff Confirm, Start/End Dates",
        "Faculty mentorship and instructor tracking kept isolated in dedicated staff records."
    )
]

for r_idx, row in enumerate(routing_data, 14):
    ws1.row_dimensions[r_idx].height = 38
    for c_idx, val in enumerate(row, 1):
        c = ws1.cell(row=r_idx, column=c_idx, value=val)
        c.font = Font(name="Segoe UI", size=9)
        c.border = thin_border
        c.alignment = Alignment(vertical="center", wrap_text=True)
        if c_idx == 3:
            c.font = Font(name="Segoe UI", size=9, bold=True, color=NAVY_HEADER)

# Section 3: Next Actions & Recommendations
ws1.cell(row=20, column=1, value="3. Immediate Next Steps & Sign-Off").font = Font(name="Segoe UI", size=12, bold=True, color=NAVY_HEADER)

steps_data = [
    ("Step 1: Scope Confirmation", "Confirm that Meeting Sites are excluded from NetSuite migration and will be handled manually in Zoho."),
    ("Step 2: Routing Sign-Off", "Approve the separation: Seminars -> Class Registrations, Products -> Sales Orders, Accounting -> Zoho Books."),
    ("Step 3: Field Creation", "Only 12 custom fields are required for Class Registrations (e.g., CEU Doc, Massage Tables, Recurring Billing)."),
    ("Step 4: Pilot Test", "Execute end-to-end transaction migration for Benchmark Customer 3458 (Mariann Sisco) with both seminar & financial records.")
]

for r_idx, (stitle, sdesc) in enumerate(steps_data, 21):
    ws1.row_dimensions[r_idx].height = 24
    c1 = ws1.cell(row=r_idx, column=1, value=stitle)
    c1.font = Font(name="Segoe UI", size=9, bold=True, color=STEEL_BLUE)
    c1.border = thin_border
    c1.alignment = Alignment(vertical="center")
    
    ws1.merge_cells(start_row=r_idx, start_column=2, end_row=r_idx, end_column=6)
    c2 = ws1.cell(row=r_idx, column=2, value=sdesc)
    c2.font = Font(name="Segoe UI", size=9)
    c2.border = thin_border
    c2.alignment = Alignment(vertical="center")


# -------------------------------------------------------------
# SHEET 2: Transaction Field Mapping Matrix
# -------------------------------------------------------------
ws2 = wb.create_sheet(title="Transaction Field Mappings")
ws2.views.sheetView[0].showGridLines = True

ws2.merge_cells("A1:G1")
ws2["A1"] = "NetSuite Transaction to Zoho Core Fields Breakdown"
ws2["A1"].font = Font(name="Segoe UI", size=13, bold=True, color=WHITE)
ws2["A1"].fill = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type="solid")
ws2["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
ws2.row_dimensions[1].height = 32

t_headers = [
    ("A2", "NetSuite Field ID", 25),
    ("B2", "NetSuite Label", 28),
    ("C2", "Destination Module", 22),
    ("D2", "Zoho Target Field Label", 28),
    ("E2", "Zoho CRM API Name", 25),
    ("F2", "Data Type", 15),
    ("G2", "Implementation Status", 25)
]

for pos, text, width in t_headers:
    cell = ws2[pos]
    style_header(cell, text, bg_color=STEEL_BLUE, font_color=WHITE, size=10, bold=True)
    ws2.column_dimensions[pos[0]].width = width
ws2.row_dimensions[2].height = 26

txn_fields = [
    ("tranid", "Invoice / Document #", "Class Registrations & Books", "Subject / Invoice Number", "Subject / Invoice_Number", "Text", "Mapped (Active)"),
    ("trandate", "Date", "Class Registrations & Books", "Invoice Date", "Invoice_Date", "Date", "Mapped (Active)"),
    ("entity", "Customer", "Class Registrations & Books", "Account Name", "Account_Name", "Lookup", "Mapped (Active)"),
    ("total", "Total Amount", "Class Registrations & Books", "Grand Total", "Grand_Total", "Currency", "Mapped (Active)"),
    ("status", "Status", "Class Registrations & Books", "Status", "Status", "Picklist", "Mapped (Active)"),
    ("duedate", "Due Date", "Class Registrations & Books", "Due Date", "Due_Date", "Date", "Mapped (Active)"),
    ("custbody_cert_ceu_doc_nee", "Cert Ceu Doc Needed", "Class Registrations", "Certificate / CEU DOC NEEDED", "Certificate_CEU_DOC_Needed", "Checkbox", "Mapped (Active)"),
    ("custbody_massage_tables", "Massage Tables", "Class Registrations", "Massage Tables", "Massage_Tables", "Text", "Mapped (Active)"),
    ("custbody_workshop_credit", "Workshop Credit", "Class Registrations", "Workshop Credit", "Workshop_Credit", "Currency", "Mapped (Active)"),
    ("custbody_recurring_billin_start", "Recurring Billing Start Date", "Class Registrations", "Recurring Billing Start Date", "Recurring_Billing_Start_Date", "Date", "Mapped (Active)"),
    ("custbody_recurring_billin_end", "Recurring Billing End Date", "Class Registrations", "Recurring Billing End Date", "Recurring_Billing_End_Date", "Date", "Mapped (Active)"),
    ("custbody_recurring_billin_freq", "Recurring Billing Frequency", "Class Registrations", "Recurring Billing Frequency", "Recurring_Billing_Frequency", "Picklist", "Mapped (Active)"),
    ("custbody_recurring_billin_next", "Recurring Billing Next Date", "Class Registrations", "Recurring Billing Next Date", "Recurring_Billing_Next_Date", "Date", "Mapped (Active)"),
    ("custbody_recurring_paymen_meth", "Recurring Payment Method", "Class Registrations", "Recurring Payment Method", "Recurring_payment_method", "Picklist", "Mapped (Active)"),
    ("item", "Line Item / Course Code", "Class Registrations (Subform)", "Product Details / Course", "Product_Details", "Subform/Lookup", "Mapped (Active)"),
    ("rate", "Item Rate / Unit Price", "Class Registrations (Subform)", "Rate", "Rate", "Currency", "Mapped (Active)"),
    ("quantity", "Quantity", "Class Registrations (Subform)", "Quantity", "Quantity", "Integer", "Mapped (Active)"),
    ("amount", "Line Total", "Class Registrations (Subform)", "Net Total", "Total", "Currency", "Mapped (Active)"),
]

for r_idx, row in enumerate(txn_fields, 3):
    ws2.row_dimensions[r_idx].height = 22
    for c_idx, val in enumerate(row, 1):
        c = ws2.cell(row=r_idx, column=c_idx, value=val)
        c.font = Font(name="Segoe UI", size=9)
        c.border = thin_border
        c.alignment = Alignment(vertical="center")
        if c_idx == 7:
            c.font = Font(name="Segoe UI", size=9, bold=True, color=ACCENT_GREEN)
            c.fill = PatternFill(start_color=LIGHT_GREEN, end_color=LIGHT_GREEN, fill_type="solid")
            c.alignment = Alignment(horizontal="center", vertical="center")

output_path = r"C:\Users\aswin\OneDrive\Desktop\ODBC\DATA MIGRATION\IAHE_Transaction_Migration_Architecture_Plan.xlsx"
wb.save(output_path)
print("Saved Excel successfully to:", output_path)

