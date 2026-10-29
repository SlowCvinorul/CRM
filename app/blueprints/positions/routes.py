from flask import flash, redirect, render_template, url_for
from sqlalchemy import func

from app.blueprints.positions import positions_bp
from app.extensions import db
from app.models import Position
from app.forms import DeleteForm, PositionForm
from app.utils import role_required


@positions_bp.get("/")
@role_required("admin", "hr")
def list_positions():
    positions = db.session.scalars(db.select(Position).order_by(Position.title)).all()
    counts = dict(db.session.execute(
        db.select(Position.id, func.count("employees.id"))
        .outerjoin(Position.employees).group_by(Position.id)
    ).all())
    return render_template(
        "positions/list.html", positions=positions, counts=counts,
        delete_form=DeleteForm(),
    )


@positions_bp.route("/new", methods=["GET", "POST"])
@role_required("admin", "hr")
def new_position():
    form = PositionForm()
    if form.validate_on_submit():
        duplicate = db.session.scalar(
            db.select(Position).where(Position.title == form.title.data.strip())
        )
        if duplicate:
            form.title.errors.append("Должность с таким названием уже существует.")
        else:
            db.session.add(Position(
                title=form.title.data.strip(),
                salary_min=form.salary_min.data,
                salary_max=form.salary_max.data,
            ))
            db.session.commit()
            flash("Должность сохранена.", "success")
            return redirect(url_for("positions.list_positions"))
    return render_template("positions/form.html", position=None, form=form)


@positions_bp.route("/<int:position_id>/edit", methods=["GET", "POST"])
@role_required("admin", "hr")
def edit_position(position_id: int):
    position = db.get_or_404(Position, position_id)
    form = PositionForm(obj=position)
    if form.validate_on_submit():
        duplicate = db.session.scalar(db.select(Position).where(
            Position.title == form.title.data.strip(), Position.id != position.id
        ))
        if duplicate:
            form.title.errors.append("Должность с таким названием уже существует.")
        else:
            position.title = form.title.data.strip()
            position.salary_min = form.salary_min.data
            position.salary_max = form.salary_max.data
            db.session.commit()
            flash("Должность сохранена.", "success")
            return redirect(url_for("positions.list_positions"))
    return render_template("positions/form.html", position=position, form=form)


@positions_bp.post("/<int:position_id>/delete")
@role_required("admin", "hr")
def delete_position(position_id: int):
    position = db.get_or_404(Position, position_id)
    if not DeleteForm().validate_on_submit():
        flash("Не удалось проверить форму удаления. Обновите страницу.", "warning")
    elif position.employees:
        flash("Нельзя удалить должность, на которой есть сотрудники.", "danger")
    else:
        db.session.delete(position)
        db.session.commit()
        flash("Должность удалена.", "success")
    return redirect(url_for("positions.list_positions"))
