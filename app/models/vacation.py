from datetime import date, datetime, timezone

from app.extensions import db


class Vacation(db.Model):
    __tablename__ = "vacations"

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(
        db.Integer, db.ForeignKey("employees.id"), nullable=False, index=True
    )
    vacation_type = db.Column(db.String(30), nullable=False, default="annual")
    date_from = db.Column(db.Date, nullable=False)
    date_to = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    comment = db.Column(db.String(500), nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    employee = db.relationship("Employee", back_populates="vacations")
    created_by = db.relationship("User")

    @property
    def days_count(self) -> int:
        return (self.date_to - self.date_from).days + 1

    @property
    def is_active_today(self) -> bool:
        today = date.today()
        return self.date_from <= today <= self.date_to

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "employee_id": self.employee_id,
            "employee_name": self.employee.full_name if self.employee else None,
            "vacation_type": self.vacation_type,
            "date_from": self.date_from.isoformat(),
            "date_to": self.date_to.isoformat(),
            "days_count": self.days_count,
            "status": self.status,
            "comment": self.comment,
            "created_by_id": self.created_by_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<Vacation {self.employee_id}: {self.date_from}..{self.date_to} ({self.status})>"
