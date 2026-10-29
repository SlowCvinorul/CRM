from datetime import date, timedelta

from flask import render_template
from sqlalchemy import func

from app.blueprints.dashboard import dashboard_bp
from app.extensions import db
from app.models import Department, Employee
from app.utils import role_required

MONTHS_RU = (
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
)
AGE_GROUPS = (("До 25", 0, 25), ("25-35", 25, 35), ("35-45", 35, 45), ("45-55", 45, 55), ("Старше 55", 55, None))


def _shift_month(year: int, month: int, offset: int) -> tuple[int, int]:
    index = year * 12 + month - 1 + offset
    return index // 12, index % 12 + 1


@dashboard_bp.get("/")
@role_required("admin", "hr", "manager")
def index():
    today = date.today()
    month_start = today.replace(day=1)
    next_month_year, next_month = _shift_month(today.year, today.month, 1)
    next_month_start = date(next_month_year, next_month, 1)
    year_ago = today - timedelta(days=365)

    total_employees = db.session.scalar(
        db.select(func.count(Employee.id)).where(Employee.status != "fired")
    ) or 0
    active_vacations = db.session.scalar(
        db.select(func.count(Employee.id)).where(Employee.status == "vacation")
    ) or 0
    new_this_month = db.session.scalar(
        db.select(func.count(Employee.id)).where(
            Employee.hire_date >= month_start, Employee.hire_date < next_month_start,
        )
    ) or 0
    fired_this_year = db.session.scalar(
        db.select(func.count(Employee.id)).where(
            Employee.status == "fired",
            Employee.fired_date >= year_ago,
        )
    ) or 0
    turnover_rate = round(fired_this_year / total_employees * 100, 1) if total_employees else 0.0

    department_rows = db.session.execute(
        db.select(Department.name, func.count(Employee.id))
        .outerjoin(Employee, (Employee.department_id == Department.id) & (Employee.status != "fired"))
        .group_by(Department.id, Department.name)
        .order_by(Department.name)
    ).all()
    department_data = {
        "labels": [row[0] for row in department_rows],
        "values": [row[1] for row in department_rows],
    }

    employees_with_birth_dates = db.session.scalars(
        db.select(Employee).where(Employee.status != "fired", Employee.birth_date.is_not(None))
    ).all()
    age_data = {"labels": [group[0] for group in AGE_GROUPS], "values": [0] * len(AGE_GROUPS)}
    for employee in employees_with_birth_dates:
        age = employee.age
        if age is None:
            continue
        for index, (_, lower, upper) in enumerate(AGE_GROUPS):
            if age >= lower and (upper is None or age < upper):
                age_data["values"][index] += 1
                break

    months = []
    hires = []
    fired = []
    for offset in range(-5, 1):
        year, month = _shift_month(today.year, today.month, offset)
        start = date(year, month, 1)
        next_year, next_number = _shift_month(year, month, 1)
        end = date(next_year, next_number, 1)
        months.append(MONTHS_RU[month - 1])
        hires.append(db.session.scalar(
            db.select(func.count(Employee.id)).where(
                Employee.hire_date >= start, Employee.hire_date < end,
            )
        ) or 0)
        fired.append(db.session.scalar(
            db.select(func.count(Employee.id)).where(
                Employee.status == "fired",
                Employee.fired_date >= start,
                Employee.fired_date < end,
            )
        ) or 0)

    hiring_data = {"labels": months, "hired": hires, "fired": fired}
    chart_data = {
        "employees_by_department": department_data,
        "age_structure": age_data,
        "hiring_dynamics": hiring_data,
    }
    return render_template(
        "dashboard/index.html", total_employees=total_employees,
        active_vacations=active_vacations, new_this_month=new_this_month,
        turnover_rate=turnover_rate, chart_data=chart_data,
    )
