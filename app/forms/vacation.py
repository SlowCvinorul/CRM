from flask_wtf import FlaskForm
from wtforms import DateField, SelectField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, ValidationError

from app.constants import VACATION_STATUSES, VACATION_TYPES


class VacationForm(FlaskForm):
    employee_id = SelectField(
        "Сотрудник", coerce=int, validators=[DataRequired("Выберите сотрудника")]
    )
    vacation_type = SelectField(
        "Тип отпуска", choices=VACATION_TYPES, validators=[DataRequired()]
    )
    date_from = DateField("Дата начала", validators=[DataRequired()])
    date_to = DateField("Дата окончания", validators=[DataRequired()])
    status = SelectField(
        "Статус", choices=VACATION_STATUSES, default="pending",
        validators=[DataRequired()],
    )
    comment = TextAreaField("Комментарий", validators=[Length(max=500)])
    submit = SubmitField("Сохранить")

    def validate_date_to(self, field) -> None:
        if self.date_from.data and field.data and self.date_from.data > field.data:
            raise ValidationError(
                "Дата окончания не может быть раньше даты начала"
            )
