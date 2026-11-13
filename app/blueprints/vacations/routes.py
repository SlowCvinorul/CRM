import calendar
from datetime import date, datetime

from flask import flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy.orm import joinedload

from app.blueprints.vacations import vacations_bp
from app.constants import VACATION_STATUSES, VACATION_TYPES
from app.extensions import db
from app.forms.vacation import VacationForm
from app.models import Department, Employee, Vacation
from app.utils import role_required
from app.services.audit_service import log_action
from app.services.document_service import generate_vacation_application, generate_vacation_order


def _sync_employee_status(employee: Employee) -> None:
    today = date.today()
    active_vacation = db.session.scalar(
        db.select(Vacation.id).where(
            Vacation.employee_id == employee.id,
            Vacation.status == "approved",
            Vacation.date_from <= today,
            Vacation.date_to >= today,
        ).limit(1)
    )
    employee.status = "vacation" if active_vacation else "active"


def _prepare_choices(form: VacationForm) -> None:
    form.employee_id.choices = [
        (employee.id, employee.full_name)
        for employee in Employee.query.order_by(Employee.full_name).all()
    ]


def _list_redirect():
    args = request.args.to_dict(flat=True)
    return redirect(url_for("vacations.list_vacations", **args))


def _has_overlap(employee_id: int, date_from: date, date_to: date, exclude_id: int | None = None) -> bool:
    query = db.select(Vacation.id).where(
        Vacation.employee_id == employee_id,
        Vacation.status.notin_(("cancelled", "rejected")),
        Vacation.date_from <= date_to,
        Vacation.date_to >= date_from,
    )
    if exclude_id is not None:
        query = query.where(Vacation.id != exclude_id)
    return db.session.scalar(query.limit(1)) is not None


def _department_overlaps(
    employee_id: int, date_from: date, date_to: date, exclude_id: int | None = None,
) -> list[Vacation]:
    """Return active/pending colleague vacations overlapping the requested period."""
    employee = db.session.get(Employee, employee_id)
    if employee is None:
        return []
    query = db.select(Vacation).join(Vacation.employee).options(
        joinedload(Vacation.employee).joinedload(Employee.department)
    ).where(
        Employee.department_id == employee.department_id,
        Employee.id != employee_id,
        Vacation.status.in_(('approved', 'pending')),
        Vacation.date_from <= date_to,
        Vacation.date_to >= date_from,
    ).order_by(Vacation.date_from, Employee.full_name)
    if exclude_id is not None:
        query = query.where(Vacation.id != exclude_id)
    return db.session.scalars(query).all()


@vacations_bp.get("/yearly")
@role_required("admin", "hr", "manager")
def yearly_view():
    """Annual vacation schedule grouped by employee and month."""
    today = date.today()
    year = request.args.get("year", today.year, type=int)
    if not 1900 <= year <= 2100:
        year = today.year

    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    # Keep the employee list independent from the year's vacation records:
    # employees without a vacation still need an empty row in the schedule.
    employees = (
        Employee.query
        .options(joinedload(Employee.department))
        .filter_by(status="active")
        .order_by(Employee.full_name)
        .all()
    )
    vacations = db.session.scalars(
        db.select(Vacation)
        .join(Vacation.employee)
        .options(joinedload(Vacation.employee))
        .where(
            Vacation.status == "approved",
            Vacation.date_from <= year_end,
            Vacation.date_to >= year_start,
        )
        .order_by(Vacation.date_from, Vacation.employee_id)
    ).all()
    month_names = (
        "Янв", "Фев", "Мар", "Апр", "Май", "Июн",
        "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек",
    )
    months = [
        {
            "number": month,
            "name": month_names[month - 1],
            "start": date(year, month, 1),
            "end": date(year, month, calendar.monthrange(year, month)[1]),
        }
        for month in range(1, 13)
    ]
    years = list(range(today.year - 5, today.year + 6))
    if year not in years:
        years.append(year)
        years.sort()
    return render_template(
        "vacations/yearly.html", year=year, years=years, months=months,
        employees=employees, vacations=vacations,
    )


def _save_form(form: VacationForm, vacation: Vacation | None = None):
    is_new = vacation is None
    old_status = vacation.status if vacation else None
    if _has_overlap(
        form.employee_id.data, form.date_from.data, form.date_to.data,
        vacation.id if vacation else None,
    ):
        flash("У сотрудника уже есть отпуск в этот период", "warning")
    if form.status.data not in ("rejected", "cancelled"):
        for overlap in _department_overlaps(
            form.employee_id.data, form.date_from.data, form.date_to.data,
            vacation.id if vacation else None,
        ):
            flash(
                f"Внимание! В отделе {overlap.employee.department.name} уже в отпуске: "
                f"{overlap.employee.full_name} (с {overlap.date_from.strftime('%d.%m.%Y')} "
                f"по {overlap.date_to.strftime('%d.%m.%Y')}). "
                "Убедитесь, что отдел не останется без сотрудников.",
                "warning",
            )
    old_employee = vacation.employee if vacation else None
    was_approved_today = bool(
        vacation and vacation.status == "approved" and vacation.is_active_today
    )
    if vacation is None:
        vacation = Vacation(created_by_id=current_user.id)
        db.session.add(vacation)
    vacation.employee_id = form.employee_id.data
    vacation.vacation_type = form.vacation_type.data
    vacation.date_from = form.date_from.data
    vacation.date_to = form.date_to.data
    vacation.status = form.status.data
    vacation.comment = form.comment.data.strip() or None
    if old_employee is not None and old_employee.id != vacation.employee_id and was_approved_today:
        _sync_employee_status(old_employee)
    if vacation.status == "approved" and vacation.is_active_today:
        vacation.employee.status = "vacation"
    elif was_approved_today:
        _sync_employee_status(vacation.employee)
    db.session.commit()
    if is_new:
        log_action(
            "create", "Vacation", vacation.id,
            f"Создана заявка на отпуск с {vacation.date_from} по {vacation.date_to}",
        )
    elif old_status != vacation.status:
        action = "approve" if vacation.status == "approved" else "reject" if vacation.status == "rejected" else "update"
        details = "Отпуск одобрен" if action == "approve" else "Отпуск отклонен" if action == "reject" else f"Статус отпуска изменён на {vacation.status}"
        log_action(action, "Vacation", vacation.id, details)
    flash("Данные отпуска сохранены.", "success")
    return _list_redirect()


@vacations_bp.get("/calendar")
@role_required("admin", "hr", "manager")
def calendar_view():
    today = date.today()
    month = request.args.get("month", today.month, type=int)
    year = request.args.get("year", today.year, type=int)
    if not 1 <= month <= 12:
        month = today.month
    if not 1900 <= year <= 2100:
        year = today.year
    department_id = request.args.get("department", type=int)
    month_start = date(year, month, 1)
    month_end = date(year, month, calendar.monthrange(year, month)[1])
    query = db.select(Vacation).join(Vacation.employee).options(
        joinedload(Vacation.employee).joinedload(Employee.department)
    ).where(
        Vacation.status == "approved",
        Vacation.date_from <= month_end,
        Vacation.date_to >= month_start,
    )
    if department_id:
        query = query.where(Employee.department_id == department_id)
    vacations = db.session.scalars(
        query.order_by(Vacation.date_from, Employee.full_name)
    ).all()
    by_day = {day: [] for day in range(1, month_end.day + 1)}
    for vacation in vacations:
        start = max(vacation.date_from, month_start)
        end = min(vacation.date_to, month_end)
        employee_parts = vacation.employee.full_name.split()
        if len(employee_parts) >= 3:
            display_name = (
                f"{employee_parts[0]} {employee_parts[1][0]}.{employee_parts[2][0]}."
            )
        elif len(employee_parts) == 2:
            display_name = f"{employee_parts[0]} {employee_parts[1][0]}."
        else:
            display_name = vacation.employee.full_name
        entry = {
            "name": display_name,
            "department": vacation.employee.department.name,
            "vacation_type": vacation.vacation_type,
        }
        for day in range(start.day, end.day + 1):
            by_day[day].append(entry)
    departments = db.session.scalars(
        db.select(Department).order_by(Department.name)
    ).all()
    month_names = (
        "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
        "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
    )
    years = list(range(today.year - 5, today.year + 6))
    if year not in years:
        years.append(year)
        years.sort()
    return render_template(
        "vacations/calendar.html", vacations=vacations, by_day=by_day,
        weeks=calendar.Calendar(firstweekday=0).monthdayscalendar(year, month),
        weekdays=("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"),
        month=month, month_name=month_names[month - 1], year=year,
        years=years, departments=departments, selected_department=department_id,
    )


@vacations_bp.get("/")
@role_required("admin", "hr")
def list_vacations():
    filters = {key: request.args.get(key, "").strip() for key in (
        "q", "department", "vacation_type", "status",
        "date_from", "date_to", "sort",
    )}
    query = db.select(Vacation).join(Vacation.employee).options(
        joinedload(Vacation.employee).joinedload(Employee.department)
    )
    if filters["q"]:
        query = query.where(Employee.full_name.ilike(f"%{filters['q']}%"))
    if filters["department"].isdigit():
        query = query.where(Employee.department_id == int(filters["department"]))
    if filters["vacation_type"] in dict(VACATION_TYPES):
        query = query.where(Vacation.vacation_type == filters["vacation_type"])
    if filters["status"] in dict(VACATION_STATUSES):
        query = query.where(Vacation.status == filters["status"])
    try:
        date_from = datetime.strptime(filters["date_from"], "%Y-%m-%d").date() if filters["date_from"] else None
        date_to = datetime.strptime(filters["date_to"], "%Y-%m-%d").date() if filters["date_to"] else None
        if date_from and date_to and date_from > date_to:
            raise ValueError
    except ValueError:
        flash("Проверьте корректность диапазона дат.", "warning")
        date_from = date_to = None
    if date_from:
        query = query.where(Vacation.date_to >= date_from)
    if date_to:
        query = query.where(Vacation.date_from <= date_to)
    sort_options = {
        "date_asc": Vacation.date_from.asc(),
        "date_desc": Vacation.date_from.desc(),
        "name_asc": Employee.full_name.asc(),
        "name_desc": Employee.full_name.desc(),
    }
    sort_key = filters["sort"] if filters["sort"] in sort_options else "date_desc"
    pagination = db.paginate(
        query.order_by(sort_options[sort_key], Vacation.id.desc()),
        page=max(request.args.get("page", 1, type=int), 1), per_page=10, error_out=False,
    )
    departments = db.session.scalars(db.select(Department).order_by(Department.name)).all()
    return render_template(
        "vacations/list.html", vacations=pagination.items, pagination=pagination,
        departments=departments, current_filters=filters,
        vacation_types=dict(VACATION_TYPES), vacation_statuses=dict(VACATION_STATUSES),
        delete_form=VacationForm(),
    )


@vacations_bp.get("/<int:vacation_id>/document/order")
@role_required("admin", "hr")
def vacation_order_document(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    return send_file(generate_vacation_order(vacation), mimetype="application/pdf",
                     as_attachment=True, download_name=f"prikaz_otpusk_{vacation.id}.pdf")


@vacations_bp.get("/<int:vacation_id>/document/application")
@role_required("admin", "hr")
def vacation_application_document(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    return send_file(generate_vacation_application(vacation), mimetype="application/pdf",
                     as_attachment=True, download_name=f"zayavlenie_otpusk_{vacation.id}.pdf")


@vacations_bp.route("/new", methods=["GET", "POST"])
@role_required("admin", "hr")
def new_vacation():
    form = VacationForm()
    _prepare_choices(form)
    employee_id = request.args.get("employee_id", type=int)
    if request.method == "GET" and employee_id and any(
        choice[0] == employee_id for choice in form.employee_id.choices
    ):
        form.employee_id.data = employee_id
    if form.validate_on_submit():
        return _save_form(form)
    return render_template("vacations/form.html", form=form)


@vacations_bp.route("/<int:vacation_id>/edit", methods=["GET", "POST"])
@role_required("admin", "hr")
def edit_vacation(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    form = VacationForm(obj=vacation)
    _prepare_choices(form)
    if form.validate_on_submit():
        return _save_form(form, vacation)
    return render_template("vacations/form.html", form=form, vacation=vacation)


@vacations_bp.post("/<int:vacation_id>/approve")
@role_required("admin", "hr")
def approve_vacation(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    vacation.status = "approved"
    if vacation.is_active_today:
        vacation.employee.status = "vacation"
    db.session.commit()
    log_action("approve", "Vacation", vacation.id, "Отпуск одобрен")
    flash("Отпуск одобрен.", "success")
    return _list_redirect()


@vacations_bp.post("/<int:vacation_id>/reject")
@role_required("admin", "hr")
def reject_vacation(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    employee = vacation.employee
    vacation.status = "rejected"
    _sync_employee_status(employee)
    db.session.commit()
    log_action("reject", "Vacation", vacation.id, "Отпуск отклонен")
    flash("Отпуск отклонён.", "success")
    return _list_redirect()


@vacations_bp.post("/<int:vacation_id>/delete")
@role_required("admin", "hr")
def delete_vacation(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    employee = vacation.employee
    db.session.delete(vacation)
    _sync_employee_status(employee)
    db.session.commit()
    log_action("delete", "Vacation", vacation_id, "Заявка на отпуск удалена")
    flash("Отпуск удалён.", "success")
    return _list_redirect()


@vacations_bp.get("/requests")
@role_required("admin", "hr", "manager")
def requests():
    """Пульт заявок на отпуск (только заявки в статусе pending)."""
    query = db.select(Vacation).join(Vacation.employee).options(
        joinedload(Vacation.employee).joinedload(Employee.department)
    ).where(Vacation.status == "pending").order_by(Vacation.created_at.desc())
    vacations = db.session.scalars(query).all()
    return render_template(
        "vacations/requests.html", vacations=vacations,
        vacation_types=dict(VACATION_TYPES), vacation_statuses=dict(VACATION_STATUSES),
        delete_form=VacationForm(),
    )
