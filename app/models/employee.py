from datetime import date, datetime, timezone

from app.extensions import db


class Employee(db.Model):
    __tablename__ = "employees"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(200), nullable=False, index=True)
    birth_date = db.Column(db.Date, nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    department_id = db.Column(
        db.Integer, db.ForeignKey("departments.id"), nullable=False
    )
    position_id = db.Column(db.Integer, db.ForeignKey("positions.id"), nullable=False)
    hire_date = db.Column(db.Date, nullable=False, default=date.today)
    fired_date = db.Column(db.Date, nullable=True)
    salary = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    department = db.relationship("Department", back_populates="employees")
    position = db.relationship("Position", back_populates="employees")
    vacations = db.relationship(
        "Vacation", back_populates="employee", cascade="all, delete-orphan"
    )
    timesheets = db.relationship(
        "Timesheet", back_populates="employee", cascade="all, delete-orphan"
    )
    trainings = db.relationship(
        "Training", back_populates="employee", cascade="all, delete-orphan"
    )
    kpis = db.relationship(
        "Kpi", back_populates="employee", cascade="all, delete-orphan"
    )
    payrolls = db.relationship(
        "Payroll", back_populates="employee", cascade="all, delete-orphan"
    )
    user = db.relationship("User", back_populates="employee", uselist=False)

    @property
    def age(self) -> int | None:
        if self.birth_date is None:
            return None
        today = date.today()
        return today.year - self.birth_date.year - (
            (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
        )

    @property
    def experience_years(self) -> int:
        today = date.today()
        return max(0, today.year - self.hire_date.year - (
            (today.month, today.day) < (self.hire_date.month, self.hire_date.day)
        ))

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "birth_date": self.birth_date.isoformat() if self.birth_date else None,
            "age": self.age,
            "phone": self.phone,
            "email": self.email,
            "department": self.department.name if self.department else None,
            "position": self.position.title if self.position else None,
            "hire_date": self.hire_date.isoformat(),
            "fired_date": self.fired_date.isoformat() if self.fired_date else None,
            "experience_years": self.experience_years,
            "salary": self.salary,
            "status": self.status,
        }

    def __repr__(self) -> str:
        return f"<Employee {self.full_name!r}>"
