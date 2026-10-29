from flask import render_template, request, send_file
from app.utils import role_required

from app.blueprints.reports import reports_bp
from app.models import Department, Employee, Vacation
from app.services.report_service import generate_employees_excel, generate_employees_pdf, generate_vacations_excel


@reports_bp.get("/")
@role_required("admin", "hr")
def index():
    return render_template("reports/index.html", departments=Department.query.order_by(Department.name).all())


def _employee_report_params():
    default_columns = ["full_name", "department", "position"]
    columns_param = request.args.get("columns")
    columns = [column.strip() for column in columns_param.split(",") if column.strip()] if columns_param is not None else default_columns
    return columns or default_columns


def _filtered_employees():
    query = Employee.query
    department_id = request.args.get("department_id", type=int)
    status = request.args.get("status")
    if department_id:
        query = query.filter(Employee.department_id == department_id)
    if status:
        query = query.filter(Employee.status == status)
    return query.all()


@reports_bp.get("/employees/excel")
@role_required("admin", "hr")
def employees_excel():
    return send_file(generate_employees_excel(_filtered_employees(), _employee_report_params()), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name="Список сотрудников.xlsx")


@reports_bp.get("/employees/pdf")
@role_required("admin", "hr")
def employees_pdf():
    return send_file(generate_employees_pdf(_filtered_employees(), _employee_report_params()), mimetype="application/pdf", as_attachment=True, download_name="Список сотрудников.pdf")


@reports_bp.get("/vacations/excel")
@role_required("admin", "hr")
def vacations_excel():
    query = Vacation.query
    department_id = request.args.get("department_id", type=int)
    if department_id:
        query = query.join(Vacation.employee).filter(Employee.department_id == department_id)
    return send_file(generate_vacations_excel(query.all()), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name="График отпусков.xlsx")
