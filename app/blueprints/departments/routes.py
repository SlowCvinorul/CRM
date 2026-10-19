from flask import flash, redirect, render_template, url_for
from flask_login import login_required
from sqlalchemy import func

from app.blueprints.departments import departments_bp
from app.extensions import db
from app.models import Department
from app.forms import DeleteForm, DepartmentForm


@departments_bp.get("/")
@login_required
def list_departments():
    departments = db.session.scalars(db.select(Department).order_by(Department.name)).all()
    counts = dict(db.session.execute(
        db.select(Department.id, func.count("employees.id"))
        .outerjoin(Department.employees).group_by(Department.id)
    ).all())
    return render_template(
        "departments/list.html", departments=departments, counts=counts,
        delete_form=DeleteForm(),
    )


@departments_bp.route("/new", methods=["GET", "POST"])
@login_required
def new_department():
    form = DepartmentForm()
    if form.validate_on_submit():
        duplicate = db.session.scalar(
            db.select(Department).where(Department.name == form.name.data.strip())
        )
        if duplicate:
            form.name.errors.append("Отдел с таким названием уже существует.")
        else:
            department = Department(
                name=form.name.data.strip(), description=form.description.data.strip() or None
            )
            db.session.add(department)
            db.session.commit()
            flash("Отдел сохранён.", "success")
            return redirect(url_for("departments.list_departments"))
    return render_template("departments/form.html", department=None, form=form)


@departments_bp.route("/<int:department_id>/edit", methods=["GET", "POST"])
@login_required
def edit_department(department_id: int):
    department = db.get_or_404(Department, department_id)
    form = DepartmentForm(obj=department)
    if form.validate_on_submit():
        duplicate = db.session.scalar(db.select(Department).where(
            Department.name == form.name.data.strip(), Department.id != department.id
        ))
        if duplicate:
            form.name.errors.append("Отдел с таким названием уже существует.")
        else:
            department.name = form.name.data.strip()
            department.description = form.description.data.strip() or None
            db.session.commit()
            flash("Отдел сохранён.", "success")
            return redirect(url_for("departments.list_departments"))
    return render_template("departments/form.html", department=department, form=form)


@departments_bp.post("/<int:department_id>/delete")
@login_required
def delete_department(department_id: int):
    department = db.get_or_404(Department, department_id)
    if not DeleteForm().validate_on_submit():
        flash("Не удалось проверить форму удаления. Обновите страницу.", "warning")
    elif department.employees:
        flash("Нельзя удалить отдел, в котором есть сотрудники.", "danger")
    else:
        db.session.delete(department)
        db.session.commit()
        flash("Отдел удалён.", "success")
    return redirect(url_for("departments.list_departments"))
