from app.extensions import db


class PaymentType(db.Model):
    __tablename__ = "payment_types"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    is_income = db.Column(db.Boolean, nullable=False, default=True)
    is_ndfl = db.Column(db.Boolean, nullable=False, default=True)
    payrolls = db.relationship("Payroll", back_populates="payment_type")

    def __repr__(self) -> str:
        return f"<PaymentType {self.name!r}>"
