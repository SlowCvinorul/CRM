from datetime import date

from flask import flash, redirect, render_template, send_file, url_for
from flask_login import current_user, login_required

from app.blueprints.profile import profile_bp
from app.constants import VACATION_TYPES
from app.extensions import db
from app.forms import ProfileForm
from app.forms.vacation import VacationForm
from app.models import Vacation
from app.services.audit_service import log_action
from app.services.document_service import (
    generate_employment_certificate,
    generate_vacation_application,
)


@profile_bp.get("/")
@login_required
def index():
    employee = current_user.employee
    if employee is None:
        return render_template("profile/index.html", employee=None)
    vacations = sorted(employee.vacations, key=lambda item: item.date_from, reverse=True)[:5]
    today = date.today()
    timesheets = sorted(
        [item for item in employee.timesheets if item.work_date.year == today.year and item.work_date.month == today.month],
        key=lambda item: item.work_date, reverse=True,
    )
    return render_template("profile/index.html", employee=employee, vacations=vacations,
                           timesheets=timesheets,
                           vacation_types=dict(VACATION_TYPES))


@profile_bp.get("/documents/employment_certificate")
@login_required
def employment_certificate_document():
    employee = current_user.employee
    if employee is None:
        return "Доступ запрещен", 403
    return send_file(
        generate_employment_certificate(employee),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"spravka_{employee.id}.pdf",
    )


@profile_bp.get("/vacations/<int:vacation_id>/application")
@login_required
def vacation_application_document(vacation_id: int):
    employee = current_user.employee
    if employee is None:
        return "Доступ запрещен", 403
    vacation = db.get_or_404(Vacation, vacation_id)
    if vacation.employee_id != employee.id:
        return "Доступ запрещен", 403
    return send_file(
        generate_vacation_application(vacation),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"zayavlenie_otpusk_{vacation.id}.pdf",
    )


@profile_bp.route("/edit", methods=["GET", "POST"])
@login_required
def edit():
    employee = current_user.employee
    if employee is None:
        flash("У вас нет карточки сотрудника. Обратитесь в HR", "warning")
        return redirect(url_for("profile.index"))
    form = ProfileForm(obj=employee)
    if form.validate_on_submit():
        employee.phone = form.phone.data.strip() or None
        employee.email = form.email.data.strip() or None
        db.session.commit()
        flash("Профиль сохранён.", "success")
        return redirect(url_for("profile.index"))
    return render_template("profile/edit.html", form=form, employee=employee)


@profile_bp.route("/vacation/new", methods=["GET", "POST"])
@login_required
def new_vacation():
    employee = current_user.employee
    if employee is None:
        flash("У вас нет карточки сотрудника. Обратитесь в HR", "warning")
        return redirect(url_for("profile.index"))
    form = VacationForm()
    form.employee_id.choices = [(employee.id, employee.full_name)]
    form.employee_id.data = employee.id
    if form.validate_on_submit():
        vacation = Vacation(
            employee_id=employee.id, vacation_type=form.vacation_type.data,
            date_from=form.date_from.data, date_to=form.date_to.data,
            status="pending", comment=form.comment.data.strip() or None,
            created_by_id=current_user.id,
        )
        db.session.add(vacation)
        db.session.commit()
        log_action(
            "create", "Vacation", vacation.id,
            f"Создана заявка на отпуск с {vacation.date_from} по {vacation.date_to}",
        )
        flash("Заявка отправлена на согласование", "success")
        return redirect(url_for("profile.index"))
    return render_template("profile/vacation_form.html", form=form, vacation_types=dict(VACATION_TYPES))
