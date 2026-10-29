import calendar
from datetime import date

from flask import jsonify, render_template, request
from app.utils import role_required

from app.blueprints.timesheets import timesheets_bp
from app.extensions import db
from app.models import Employee, Timesheet

WEEKDAYS_RU = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
STATUS_LABELS = {"W": "Явка", "V": "Отпуск", "S": "Больничный", "A": "Прогул"}
VALID_STATUSES = set(STATUS_LABELS)


@timesheets_bp.get("/")
@role_required("admin", "hr", "manager")
def index():
    employees = db.session.scalars(
        db.select(Employee).where(Employee.status != "fired").order_by(Employee.full_name)
    ).all()
    today = date.today()
    employee_id = request.args.get("employee_id", type=int)
    month = request.args.get("month", today.month, type=int)
    year = request.args.get("year", today.year, type=int)
    if not 1 <= month <= 12:
        month = today.month
    if not 1900 <= year <= 2100:
        year = today.year
    employee = db.session.get(Employee, employee_id) if employee_id else None
    weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
    status_by_day = {}
    if employee:
        month_start = date(year, month, 1)
        month_end = date(year, month, calendar.monthrange(year, month)[1])
        records = db.session.scalars(db.select(Timesheet).where(
            Timesheet.employee_id == employee.id,
            Timesheet.work_date >= month_start,
            Timesheet.work_date <= month_end,
        )).all()
        status_by_day = {record.work_date.day: record.status for record in records}
    return render_template(
        "timesheets/index.html", employees=employees, employee=employee,
        selected_employee_id=employee_id, month=month, year=year, weeks=weeks,
        weekdays=WEEKDAYS_RU, status_by_day=status_by_day,
        status_labels=STATUS_LABELS,
    )


@timesheets_bp.post("/mark")
@role_required("admin", "hr", "manager")
def mark():
    employee_id = request.form.get("employee_id", type=int)
    raw_date = request.form.get("work_date", "")
    status = request.form.get("status", "")
    if not employee_id or status not in VALID_STATUSES:
        return jsonify(success=False, error="Некорректные данные табеля."), 400
    try:
        work_date = date.fromisoformat(raw_date)
    except (TypeError, ValueError):
        return jsonify(success=False, error="Некорректная дата."), 400
    employee = db.session.get(Employee, employee_id)
    if employee is None:
        return jsonify(success=False, error="Сотрудник не найден."), 404
    entry = db.session.scalar(db.select(Timesheet).where(
        Timesheet.employee_id == employee_id,
        Timesheet.work_date == work_date,
    ))
    if entry is None:
        entry = Timesheet(employee_id=employee_id, work_date=work_date, status=status)
        db.session.add(entry)
    else:
        entry.status = status
    db.session.commit()
    return jsonify(success=True, status=status, label=STATUS_LABELS[status])
