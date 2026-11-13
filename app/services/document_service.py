"""Generation of official personnel documents in PDF format.

The functions in this module deliberately accept model instances rather than
querying the database.  This keeps document generation usable from views,
background jobs, and tests alike.
"""

from datetime import date
from html import escape
from io import BytesIO
from pathlib import Path

from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


_FONT_DIR = Path(__file__).resolve().parents[1] / "static" / "fonts"
_REGULAR_FONT = _FONT_DIR / "DejaVuSans.ttf"
_BOLD_FONT = _FONT_DIR / "DejaVuSans-Bold.ttf"


def _register_fonts() -> None:
    if not _REGULAR_FONT.exists():
        raise FileNotFoundError(f"Не найден шрифт для PDF: {_REGULAR_FONT}")
    if "DejaVuSans" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVuSans", str(_REGULAR_FONT)))
    # A bold face is shipped with the project.  Falling back to the regular
    # face keeps the service usable in installations containing only one file.
    if _BOLD_FONT.exists() and "DejaVuSans-Bold" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(_BOLD_FONT)))


_register_fonts()
_bold_face = "DejaVuSans-Bold" if "DejaVuSans-Bold" in pdfmetrics.getRegisteredFontNames() else "DejaVuSans"
style_normal = ParagraphStyle("DocumentNormal", fontName="DejaVuSans", fontSize=12,
                              leading=17, alignment=TA_JUSTIFY, firstLineIndent=12.5 * mm)
style_bold = ParagraphStyle("DocumentBold", parent=style_normal, fontName=_bold_face,
                            firstLineIndent=0)
style_title = ParagraphStyle("DocumentTitle", parent=style_bold, fontSize=14,
                             leading=20, alignment=TA_CENTER)
style_header = ParagraphStyle("DocumentHeader", parent=style_normal, fontSize=11,
                              leading=15, alignment=TA_RIGHT, firstLineIndent=0)
style_signature = ParagraphStyle("DocumentSignature", parent=style_normal,
                                 alignment=TA_RIGHT, firstLineIndent=0)
style_center = ParagraphStyle("DocumentCenter", parent=style_normal,
                              alignment=TA_CENTER, firstLineIndent=0)
style_company = ParagraphStyle("DocumentCompany", parent=style_bold, alignment=TA_CENTER)
style_date = ParagraphStyle("DocumentDate", parent=style_normal, firstLineIndent=0)


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (date,)):
        return value.strftime("%d.%m.%Y")
    return str(value)


def _employee_values(employee):
    return (escape(_text(getattr(employee, "full_name", ""))),
            escape(_text(getattr(getattr(employee, "position", None), "title", ""))),
            escape(_text(getattr(getattr(employee, "department", None), "name", ""))),
            _text(getattr(employee, "hire_date", "")),
            _text(getattr(employee, "fired_date", "")),
            _text(getattr(employee, "salary", "")))


def _build(story) -> BytesIO:
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=A4, leftMargin=20 * mm, rightMargin=10 * mm,
                                 topMargin=20 * mm, bottomMargin=20 * mm)
    document.build(story)
    output.seek(0)
    return output


def _company_header():
    return [Paragraph("ООО «Ваша компания»", style_company), Spacer(1, 8 * mm)]


def generate_hire_order(employee, order_id=None) -> BytesIO:
    full_name, position, department, hire_date, _, salary = _employee_values(employee)
    number = getattr(employee, "id", "") if order_id is None else order_id
    story = _company_header() + [Paragraph(f"ПРИКАЗ № {escape(_text(number))} от {hire_date}", style_title),
        Spacer(1, 5 * mm), Paragraph("О приеме на работу", style_center), Spacer(1, 10 * mm),
        Paragraph(f"Принять на работу {full_name} на должность {position} в отдел {department} с {hire_date} с окладом {escape(salary)} руб.", style_normal),
        Spacer(1, 20 * mm), Paragraph("Директор _____________ / И.И. Иванов /", style_signature)]
    return _build(story)


def generate_fire_order(employee, order_id=None) -> BytesIO:
    full_name, position, _, _, fired_date, _ = _employee_values(employee)
    number = getattr(employee, "id", "") if order_id is None else order_id
    story = _company_header() + [Paragraph(f"ПРИКАЗ № {escape(_text(number))} от {fired_date}", style_title),
        Spacer(1, 5 * mm), Paragraph("Об увольнении", style_center), Spacer(1, 10 * mm),
        Paragraph(f"Уволить {full_name} с должности {position} {fired_date} по собственному желанию.", style_normal),
        Spacer(1, 20 * mm), Paragraph("Директор _____________ / И.И. Иванов /", style_signature)]
    return _build(story)


def generate_vacation_order(vacation, order_id=None) -> BytesIO:
    employee = vacation.employee
    full_name, position, _, _, _, _ = _employee_values(employee)
    number = getattr(vacation, "id", "") if order_id is None else order_id
    date_from, date_to = _text(vacation.date_from), _text(vacation.date_to)
    days = getattr(vacation, "days_count", (vacation.date_to - vacation.date_from).days + 1)
    story = _company_header() + [Paragraph(f"ПРИКАЗ № {escape(_text(number))} от {_text(date.today())}", style_title),
        Spacer(1, 10 * mm), Paragraph(f"Предоставить {full_name} ({position}) ежегодный оплачиваемый отпуск с {date_from} по {date_to} на {escape(_text(days))} календарных дней.", style_normal),
        Spacer(1, 20 * mm), Paragraph("Директор _____________ / И.И. Иванов /", style_signature)]
    return _build(story)


def generate_employment_certificate(employee) -> BytesIO:
    full_name, position, _, hire_date, _, salary = _employee_values(employee)
    story = _company_header() + [Paragraph("СПРАВКА", style_title), Spacer(1, 12 * mm),
        Paragraph(f"Настоящая справка выдана {full_name} в том, что он(а) действительно работает в ООО «Ваша компания» в должности {position} с {hire_date} по настоящее время. Средний месячный доход: {escape(salary)} руб.", style_normal),
        Spacer(1, 20 * mm), Paragraph(f"Дата: {_text(date.today())}", style_date), Spacer(1, 12 * mm),
        Paragraph("Директор _____________ / И.И. Иванов /", style_signature)]
    return _build(story)


def generate_vacation_application(vacation) -> BytesIO:
    employee = vacation.employee
    full_name, position, _, _, _, _ = _employee_values(employee)
    date_from, date_to = _text(vacation.date_from), _text(vacation.date_to)
    days = getattr(vacation, "days_count", (vacation.date_to - vacation.date_from).days + 1)
    header = Paragraph(f"Директору ООО «Ваша компания»<br/>Иванову И.И.<br/>от {full_name}<br/>должность: {position}", style_header)
    story = [header, Spacer(1, 15 * mm), Paragraph("ЗАЯВЛЕНИЕ", style_title), Spacer(1, 12 * mm),
        Paragraph(f"Прошу предоставить мне ежегодный оплачиваемый отпуск с {date_from} по {date_to} на {escape(_text(days))} календарных дней.", style_normal),
        Spacer(1, 25 * mm), Table([[Paragraph(_text(date.today()), style_date), Paragraph("_____________ / ______________ /", style_signature)]], colWidths=[80 * mm, 80 * mm], hAlign="LEFT", style=TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM")]))]
    return _build(story)
