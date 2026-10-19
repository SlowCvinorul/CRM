from app.extensions import db


class Position(db.Model):
    __tablename__ = "positions"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), unique=True, nullable=False)
    salary_min = db.Column(db.Integer, nullable=True)
    salary_max = db.Column(db.Integer, nullable=True)
    employees = db.relationship("Employee", back_populates="position")

    def __repr__(self) -> str:
        return f"<Position {self.title!r}>"
