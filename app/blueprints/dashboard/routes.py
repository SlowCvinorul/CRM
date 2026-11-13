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

    active_employees = db.session.scalars(
        db.select(Employee).where(Employee.status != "fired")
    ).all()
    total_employees = len(active_employees)
    salaries = [employee.salary for employee in active_employees if employee.salary is not None]
    experiences = [employee.experience_years for employee in active_employees]
    avg_salary = round(sum(salaries) / len(salaries)) if salaries else 0
    avg_experience = round(sum(experiences) / len(experiences), 1) if experiences else 0.0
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
        db.select(Department, func.count(Employee.id), func.avg(Employee.salary))
        .outerjoin(Employee, (Employee.department_id == Department.id) & (Employee.status != "fired"))
        .group_by(Department.id, Department.name)
        .order_by(Department.name)
    ).all()
    department_data_rows = []
    for department, count, department_avg_salary in department_rows:
        department_employees = [employee for employee in active_employees if employee.department_id == department.id]
        department_experience = round(
            sum(employee.experience_years for employee in department_employees) / len(department_employees), 1
        ) if department_employees else 0.0
        department_data_rows.append({
            "name": department.name,
            "count": count,
            "avg_salary": round(department_avg_salary) if department_avg_salary is not None else 0,
            "avg_experience": department_experience,
        })
    department_data = {
        "labels": [row["name"] for row in department_data_rows],
        "values": [row["count"] for row in department_data_rows],
    }

    employees_with_birth_dates = [employee for employee in active_employees if employee.birth_date is not None]
    age_data = {"labels": [group[0] for group in AGE_GROUPS], "values": [0] * len(AGE_GROUPS)}
    for employee in employees_with_birth_dates:
        age = employee.age
        if age is None:
            continue
        for index, (_, lower, upper) in enumerate(AGE_GROUPS):
            if age >= lower and (upper is None or age < upper):
                age_data["values"][index] += 1
                break

    chart_data = {"employees_by_department": department_data, "age_structure": age_data}
    return render_template(
        "dashboard/index.html", total_employees=total_employees,
        avg_salary=avg_salary, avg_experience=avg_experience,
        new_this_month=new_this_month, turnover_rate=turnover_rate,
        department_rows=department_data_rows, chart_data=chart_data,
    )
