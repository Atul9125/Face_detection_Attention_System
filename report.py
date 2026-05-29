import os
import json
from datetime import datetime, date
import calendar
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

# ── Monthly Data Collect karo ─────────────────────────────────────────────
def get_monthly_data(year, month):
    students_file = "models/students.json"
    if not os.path.exists(students_file):
        return {}, []

    with open(students_file, 'r') as f:
        students = json.load(f)

    _, days_in_month = calendar.monthrange(year, month)
    all_days = [
        f"{year}-{month:02d}-{d:02d}"
        for d in range(1, days_in_month + 1)
        if date(year, month, d).weekday() < 6
    ]

    report = {}
    for enrollment, student in students.items():
        report[enrollment] = {
            "naam":       student['naam'],
            "enrollment": enrollment,
            "branch":     student['branch'],
            "year":       student['year'],
            "section":    student['section'],
            "days":       {}
        }
        for day in all_days:
            att_file = f"attendance/attendance_{day}.json"
            if os.path.exists(att_file):
                with open(att_file, 'r') as f:
                    records = json.load(f)
                report[enrollment]["days"][day] = "P" if enrollment in records else "A"
            else:
                report[enrollment]["days"][day] = "-"

    return report, all_days

# ── Excel Report ──────────────────────────────────────────────────────────
def generate_excel(year, month):
    report, all_days = get_monthly_data(year, month)
    if not report:
        return None

    wb = Workbook()
    ws = wb.active
    month_name = calendar.month_name[month]
    ws.title = f"{month_name} {year}"

    green  = PatternFill("solid", fgColor="1D9E75")
    blue   = PatternFill("solid", fgColor="185FA5")
    gray   = PatternFill("solid", fgColor="F0F0F0")
    white  = Font(color="FFFFFF", bold=True)
    center = Alignment(horizontal="center", vertical="center")
    thin   = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'),  bottom=Side(style='thin')
    )

    # Title — total columns calculate karo
    total_cols = 6 + len(all_days) + 3
    last_col   = get_column_letter(total_cols)
    ws.merge_cells(f"A1:{last_col}1")
    ws["A1"]           = f"Monthly Attendance Report — {month_name} {year}"
    ws["A1"].font      = Font(size=14, bold=True, color="FFFFFF")
    ws["A1"].fill      = blue
    ws["A1"].alignment = center

    # Header row
    headers = ["#", "Naam", "Enrollment", "Branch", "Year", "Section"] + \
              [d.split("-")[2] for d in all_days] + ["Present", "Absent", "%"]

    for col, h in enumerate(headers, 1):
        cell           = ws.cell(row=2, column=col, value=h)
        cell.fill      = green
        cell.font      = white
        cell.alignment = center
        cell.border    = thin
        col_letter     = get_column_letter(col)  # ← FIX YAHAN HAI
        ws.column_dimensions[col_letter].width = 5 if col > 6 else 15

    # Data rows
    for row_num, (enrollment, data) in enumerate(report.items(), 3):
        present = list(data['days'].values()).count("P")
        absent  = list(data['days'].values()).count("A")
        total   = present + absent
        pct     = round(present / total * 100, 1) if total > 0 else 0

        row_data = [
            row_num - 2,
            data['naam'],
            enrollment,
            data['branch'],
            data['year'],
            data['section']
        ] + list(data['days'].values()) + [present, absent, f"{pct}%"]

        for col, val in enumerate(row_data, 1):
            cell           = ws.cell(row=row_num, column=col, value=val)
            cell.alignment = center
            cell.border    = thin
            cell.fill      = gray if row_num % 2 == 0 else PatternFill()

            if val == "P":
                cell.fill = PatternFill("solid", fgColor="C8F7C5")
            elif val == "A":
                cell.fill = PatternFill("solid", fgColor="FADBD8")

    os.makedirs("reports", exist_ok=True)
    path = f"reports/attendance_{year}_{month:02d}.xlsx"
    wb.save(path)
    return path

# ── PDF Report ────────────────────────────────────────────────────────────
def generate_pdf(year, month):
    report, all_days = get_monthly_data(year, month)
    if not report:
        return None

    os.makedirs("reports", exist_ok=True)
    path       = f"reports/attendance_{year}_{month:02d}.pdf"
    doc        = SimpleDocTemplate(path, pagesize=landscape(A4))
    elements   = []
    styles     = getSampleStyleSheet()
    month_name = calendar.month_name[month]

    elements.append(Paragraph(
        f"<b>Monthly Attendance Report — {month_name} {year}</b>",
        styles['Title']
    ))
    elements.append(Spacer(1, 12))

    short_days = [d.split("-")[2] for d in all_days]
    header = ["#", "Naam", "Enrollment", "Br", "Yr", "Sec"] + \
             short_days + ["P", "A", "%"]

    table_data = [header]
    for i, (enrollment, data) in enumerate(report.items(), 1):
        present = list(data['days'].values()).count("P")
        absent  = list(data['days'].values()).count("A")
        total   = present + absent
        pct     = round(present / total * 100, 1) if total > 0 else 0

        row = [
            i,
            data['naam'][:15],
            enrollment,
            data['branch'],
            data['year'],
            data['section']
        ] + list(data['days'].values()) + [present, absent, f"{pct}%"]
        table_data.append(row)

    col_widths = [20, 80, 90, 30, 20, 25] + [16] * len(all_days) + [20, 20, 25]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND',  (0, 0), (-1, 0), colors.HexColor('#185FA5')),
        ('TEXTCOLOR',   (0, 0), (-1, 0), colors.white),
        ('FONTNAME',    (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE',    (0, 0), (-1, -1), 7),
        ('ALIGN',       (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN',      (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID',        (0, 0), (-1, -1), 0.3, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1),
         [colors.HexColor('#F9F9F9'), colors.white]),
    ]))

    for row_idx, (enrollment, data) in enumerate(report.items(), 1):
        for col_idx, val in enumerate(data['days'].values(), 6):
            if val == "P":
                table.setStyle(TableStyle([
                    ('BACKGROUND', (col_idx, row_idx),
                     (col_idx, row_idx), colors.HexColor('#C8F7C5'))
                ]))
            elif val == "A":
                table.setStyle(TableStyle([
                    ('BACKGROUND', (col_idx, row_idx),
                     (col_idx, row_idx), colors.HexColor('#FADBD8'))
                ]))

    elements.append(table)
    doc.build(elements)
    return path