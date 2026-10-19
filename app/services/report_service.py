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
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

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

def generate_employees_excel(employees) -> BytesIO:
    rows = [[e.full_name, e.department.name if e.department else "", e.position.title if e.position else "", e.hire_date, e.experience_years, e.salary, STATUS_RU.get(e.status, e.status)] for e in employees]
    return _write_excel(["ФИО", "Отдел", "Должность", "Дата приёма", "Стаж", "Зарплата", "Статус"], rows)

def generate_vacations_excel(vacations) -> BytesIO:
    rows = [[v.employee.full_name if v.employee else "", v.employee.department.name if v.employee and v.employee.department else "", VACATION_TYPE_RU.get(v.vacation_type, v.vacation_type), v.date_from, v.date_to, v.days_count, VACATION_STATUS_RU.get(v.status, v.status)] for v in vacations]
    return _write_excel(["ФИО", "Отдел", "Тип отпуска", "Дата с", "Дата по", "Дней", "Статус"], rows)

def generate_employees_pdf(employees) -> BytesIO:
    font_path = Path(__file__).resolve().parents[1] / "static" / "fonts" / "DejaVuSans.ttf"
    if not font_path.exists():
        raise FileNotFoundError(f"Не найден шрифт для PDF: {font_path}")
    if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVu", str(font_path)))
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=landscape(A4), rightMargin=12 * mm, leftMargin=12 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("ReportTitle", parent=styles["Title"], fontName="DejaVu")
    normal_style = ParagraphStyle("ReportNormal", parent=styles["Normal"], fontName="DejaVu")
    data = [["ФИО", "Отдел", "Должность", "Дата приёма", "Стаж", "Зарплата", "Статус"]]
    data.extend([[e.full_name, e.department.name if e.department else "", e.position.title if e.position else "", e.hire_date.strftime("%d.%m.%Y"), str(e.experience_years), f"{e.salary:,}".replace(",", " ") if e.salary is not None else "—", STATUS_RU.get(e.status, e.status)] for e in employees])
    table = Table(data, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9eef2")),
        ("FONTNAME", (0, 0), (-1, -1), "DejaVu"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#b8c2cc")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    document.build([Paragraph("Списочный состав сотрудников", title_style), Spacer(1, 4 * mm), Paragraph(f"Дата формирования: {date.today().strftime('%d.%m.%Y')}", normal_style), Spacer(1, 6 * mm), table])
    output.seek(0)
    return output
