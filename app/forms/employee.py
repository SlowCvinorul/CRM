from flask_wtf import FlaskForm
from datetime import date

from wtforms import DateField, IntegerField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional

EMPLOYEE_STATUSES = [
    ("active", "Активен"),
    ("vacation", "В отпуске"),
    ("fired", "Уволен"),
]


class EmployeeForm(FlaskForm):
    full_name = StringField("ФИО", validators=[DataRequired(), Length(min=1, max=200)])
    birth_date = DateField("Дата рождения", format="%Y-%m-%d", validators=[Optional()])
    phone = StringField("Телефон", validators=[Optional(), Length(max=30)])
    email = StringField("Email", validators=[Optional(), Email(), Length(max=120)])
    department_id = SelectField("Отдел", coerce=int, validators=[DataRequired()])
    position_id = SelectField("Должность", coerce=int, validators=[DataRequired()])
    hire_date = DateField(
        "Дата приёма", format="%Y-%m-%d", default=date.today,
        validators=[DataRequired()],
    )
    salary = IntegerField("Зарплата", validators=[Optional(), NumberRange(min=0)])
    status = SelectField("Статус", choices=EMPLOYEE_STATUSES, validators=[DataRequired()])
    submit = SubmitField("Сохранить")
