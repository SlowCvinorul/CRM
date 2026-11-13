from flask import flash, redirect, render_template, url_for

from app.blueprints.payments import payments_bp
from app.extensions import db
from app.forms import PaymentTypeForm
from app.models import PaymentType
from app.utils import role_required


@payments_bp.get("/")
@role_required("admin", "hr")
def list_payment_types():
    payment_types = db.session.scalars(db.select(PaymentType).order_by(PaymentType.name)).all()
    return render_template("payments/list.html", payment_types=payment_types)


@payments_bp.route("/new", methods=["GET", "POST"])
@role_required("admin", "hr")
def new_payment_type():
    form = PaymentTypeForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        if db.session.scalar(db.select(PaymentType).where(PaymentType.name == name)):
            form.name.errors.append("Вид выплаты с таким названием уже существует.")
        else:
            db.session.add(PaymentType(name=name, is_income=form.is_income.data, is_ndfl=form.is_ndfl.data))
            db.session.commit()
            flash("Вид выплаты сохранён.", "success")
            return redirect(url_for("payments.list_payment_types"))
    return render_template("payments/form.html", payment_type=None, form=form)


@payments_bp.route("/<int:payment_type_id>/edit", methods=["GET", "POST"])
@role_required("admin", "hr")
def edit_payment_type(payment_type_id: int):
    payment_type = db.get_or_404(PaymentType, payment_type_id)
    form = PaymentTypeForm(obj=payment_type)
    if form.validate_on_submit():
        name = form.name.data.strip()
        if db.session.scalar(db.select(PaymentType).where(PaymentType.name == name, PaymentType.id != payment_type.id)):
            form.name.errors.append("Вид выплаты с таким названием уже существует.")
        else:
            payment_type.name = name
            payment_type.is_income = form.is_income.data
            payment_type.is_ndfl = form.is_ndfl.data
            db.session.commit()
            flash("Вид выплаты сохранён.", "success")
            return redirect(url_for("payments.list_payment_types"))
    return render_template("payments/form.html", payment_type=payment_type, form=form)
