from datetime import date, datetime

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.orm import joinedload

from app.blueprints.vacations import vacations_bp
from app.constants import VACATION_STATUSES, VACATION_TYPES
from app.extensions import db
from app.forms.vacation import VacationForm
from app.models import Department, Employee, Vacation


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


def _save_form(form: VacationForm, vacation: Vacation | None = None):
    if _has_overlap(
        form.employee_id.data, form.date_from.data, form.date_to.data,
        vacation.id if vacation else None,
    ):
        flash("У сотрудника уже есть отпуск в этот период", "warning")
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
    flash("Данные отпуска сохранены.", "success")
    return _list_redirect()


@vacations_bp.get("/")
@login_required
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


@vacations_bp.route("/new", methods=["GET", "POST"])
@login_required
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
@login_required
def edit_vacation(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    form = VacationForm(obj=vacation)
    _prepare_choices(form)
    if form.validate_on_submit():
        return _save_form(form, vacation)
    return render_template("vacations/form.html", form=form, vacation=vacation)


@vacations_bp.post("/<int:vacation_id>/approve")
@login_required
def approve_vacation(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    vacation.status = "approved"
    if vacation.is_active_today:
        vacation.employee.status = "vacation"
    db.session.commit()
    flash("Отпуск одобрен.", "success")
    return _list_redirect()


@vacations_bp.post("/<int:vacation_id>/reject")
@login_required
def reject_vacation(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    employee = vacation.employee
    vacation.status = "rejected"
    _sync_employee_status(employee)
    db.session.commit()
    flash("Отпуск отклонён.", "success")
    return _list_redirect()


@vacations_bp.post("/<int:vacation_id>/delete")
@login_required
def delete_vacation(vacation_id: int):
    vacation = db.get_or_404(Vacation, vacation_id)
    employee = vacation.employee
    db.session.delete(vacation)
    _sync_employee_status(employee)
    db.session.commit()
    flash("Отпуск удалён.", "success")
    return _list_redirect()
