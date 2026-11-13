from app.extensions import db
from decimal import Decimal, ROUND_HALF_UP


class Payroll(db.Model):
    __tablename__ = "payrolls"

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False)
    payment_type_id = db.Column(db.Integer, db.ForeignKey("payment_types.id"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    date = db.Column(db.Date, nullable=False)
    period_month = db.Column(db.Integer, nullable=False)
    period_year = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.String(200), nullable=True)

    employee = db.relationship("Employee", back_populates="payrolls")
    payment_type = db.relationship("PaymentType", back_populates="payrolls")

    @property
    def ndfl_amount(self) -> Decimal:
        if not self.payment_type or not self.payment_type.is_ndfl:
            return Decimal("0.00")
        return (self.amount * Decimal("0.13")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def net_amount(self) -> Decimal:
        amount = self.amount - self.ndfl_amount if self.payment_type.is_income else -self.amount
        return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
