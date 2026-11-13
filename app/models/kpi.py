from app.extensions import db


class Kpi(db.Model):
    __tablename__ = "kpis"

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    target_value = db.Column(db.String(50), nullable=True)
    period_start = db.Column(db.Date, nullable=False)
    period_end = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="in_progress")
    score = db.Column(db.Integer, nullable=True)
    comment = db.Column(db.Text, nullable=True)

    employee = db.relationship("Employee", back_populates="kpis")
