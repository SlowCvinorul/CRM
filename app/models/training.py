from app.extensions import db


class Training(db.Model):
    __tablename__ = "trainings"

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False)
    course_name = db.Column(db.String(200), nullable=False)
    completed_date = db.Column(db.Date, nullable=False)
    certificate_number = db.Column(db.String(50), nullable=True)
    employee = db.relationship("Employee", back_populates="trainings")
