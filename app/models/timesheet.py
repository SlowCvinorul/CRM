from app.extensions import db


class Timesheet(db.Model):
    __tablename__ = "timesheets"
    __table_args__ = (
        db.UniqueConstraint("employee_id", "work_date", name="uq_timesheet_employee_work_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(
        db.Integer, db.ForeignKey("employees.id"), nullable=False, index=True
    )
    work_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(1), nullable=False, default="W")
    hours = db.Column(db.Integer, nullable=False, default=8)

    employee = db.relationship("Employee", back_populates="timesheets")

    def __repr__(self) -> str:
        return f"<Timesheet employee={self.employee_id} date={self.work_date} status={self.status}>"
