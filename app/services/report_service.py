from datetime import date
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

STATUS_RU = {"active": "Активен", "vacation": "В отпуске", "fired": "Уволен"}
VACATION_TYPE_RU = {"annual": "Ежегодный оплачиваемый", "sick": "Больничный", "unpaid": "Без сохранения зарплаты", "maternity": "Декретный", "study": "Учебный"}
VACATION_STATUS_RU = {"pending": "На согласовании", "approved": "Одобрен", "rejected": "Отклонён", "cancelled": "Отменён"}

def _write_excel(headers, rows) -> BytesIO:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append(row)
    for column_cells in sheet.columns:
        width = max(len(str(cell.value or "")) for cell in column_cells)
        sheet.column_dimensions[get_column_letter(column_cells[0].column)].width = min(width + 2, 50)
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return output

def generate_employees_excel(employees, selected_columns=None) -> BytesIO:
    """Build an employee workbook containing only the requested columns."""
    ALL_FIELDS = {
        "full_name": "ФИО",
        "department": "Отдел",
        "position": "Должность",
        "hire_date": "Дата приема",
        "salary": "Зарплата",
        "status": "Статус",
        "phone": "Телефон",
        "email": "Email",
    }
    default_columns = ["full_name", "department", "position"]
    selected_columns = selected_columns or default_columns
    selected_columns = [column for column in selected_columns if column in ALL_FIELDS]
    if not selected_columns:
        selected_columns = default_columns

    def value_for(employee, field):
        if field == "full_name":
            return employee.full_name
        if field == "department":
            return employee.department.name if employee.department else ""
        if field == "position":
            return employee.position.title if employee.position else ""
        if field == "status":
            return STATUS_RU.get(employee.status, employee.status)
        return getattr(employee, field, "")

    rows = [[value_for(employee, field) for field in selected_columns] for employee in employees]
    return _write_excel([ALL_FIELDS[field] for field in selected_columns], rows)

def generate_vacations_excel(vacations) -> BytesIO:
    rows = [[v.employee.full_name if v.employee else "", v.employee.department.name if v.employee and v.employee.department else "", VACATION_TYPE_RU.get(v.vacation_type, v.vacation_type), v.date_from, v.date_to, v.days_count, VACATION_STATUS_RU.get(v.status, v.status)] for v in vacations]
    return _write_excel(["ФИО", "Отдел", "Тип отпуска", "Дата с", "Дата по", "Дней", "Статус"], rows)

def generate_employees_pdf(employees, selected_columns=None) -> BytesIO:
    ALL_FIELDS = {
        "full_name": "ФИО", "department": "Отдел", "position": "Должность",
        "hire_date": "Дата приема", "salary": "Зарплата", "status": "Статус",
        "phone": "Телефон", "email": "Email",
    }
    default_columns = ["full_name", "department", "position"]
    selected_columns = selected_columns or default_columns
    selected_columns = [column for column in selected_columns if column in ALL_FIELDS] or default_columns

    def value_for(employee, field):
        if field == "department":
            return employee.department.name if employee.department else ""
        if field == "position":
            return employee.position.title if employee.position else ""
        if field == "hire_date":
            return employee.hire_date.strftime("%d.%m.%Y") if employee.hire_date else ""
        if field == "salary":
            return f"{employee.salary:,}".replace(",", " ") if employee.salary is not None else "—"
        if field == "status":
            return STATUS_RU.get(employee.status, employee.status)
        return getattr(employee, field, "") or ""

    font_path = Path(__file__).resolve().parents[1] / "static" / "fonts" / "DejaVuSans.ttf"
    if not font_path.exists():
        raise FileNotFoundError(f"Не найден шрифт для PDF: {font_path}")
    if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVu", str(font_path)))
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=landscape(A4), rightMargin=12 * mm, leftMargin=12 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("ReportTitle", parent=styles["Title"], fontName="DejaVu", fontSize=15)
    normal_style = ParagraphStyle("ReportNormal", parent=styles["Normal"], fontName="DejaVu", fontSize=8)
    cell_style = ParagraphStyle("ReportCell", parent=normal_style, fontSize=8, leading=9)
    header_style = ParagraphStyle("ReportHeader", parent=cell_style, fontName="DejaVu")
    data = [[Paragraph(ALL_FIELDS[field], header_style) for field in selected_columns]]
    data.extend([[Paragraph(str(value_for(employee, field)), cell_style) for field in selected_columns] for employee in employees])
    available_width = landscape(A4)[0] - 24 * mm
    table = LongTable(data, colWidths=[available_width / len(selected_columns)] * len(selected_columns), repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9eef2")),
        ("FONTNAME", (0, 0), (-1, -1), "DejaVu"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#b8c2cc")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    document.build([Paragraph("Списочный состав сотрудников", title_style), Spacer(1, 4 * mm), Paragraph(f"Дата формирования: {date.today().strftime('%d.%m.%Y')}", normal_style), Spacer(1, 6 * mm), table])
    output.seek(0)
    return output
