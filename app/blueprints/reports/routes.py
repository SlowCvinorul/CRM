from flask import render_template, send_file
from app.utils import role_required

from app.blueprints.reports import reports_bp
from app.models import Employee, Vacation
from app.services.report_service import generate_employees_excel, generate_employees_pdf, generate_vacations_excel


@reports_bp.get("/")
@role_required("admin", "hr")
def index():
    return render_template("reports/index.html")


@reports_bp.get("/employees/excel")
@role_required("admin", "hr")
def employees_excel():
    return send_file(generate_employees_excel(Employee.query.all()), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name="Список сотрудников.xlsx")


@reports_bp.get("/employees/pdf")
@role_required("admin", "hr")
def employees_pdf():
    return send_file(generate_employees_pdf(Employee.query.all()), mimetype="application/pdf", as_attachment=True, download_name="Список сотрудников.pdf")


@reports_bp.get("/vacations/excel")
@role_required("admin", "hr")
def vacations_excel():
    return send_file(generate_vacations_excel(Vacation.query.all()), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name="График отпусков.xlsx")
