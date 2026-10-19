from flask_wtf import FlaskForm
from wtforms import IntegerField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, ValidationError


class PositionForm(FlaskForm):
    title = StringField("Название", validators=[DataRequired(), Length(min=1, max=120)])
    salary_min = IntegerField("Зарплата от", validators=[Optional(), NumberRange(min=0)])
    salary_max = IntegerField("Зарплата до", validators=[Optional(), NumberRange(min=0)])
    submit = SubmitField("Сохранить")

    def validate_salary_max(self, field: IntegerField) -> None:
        minimum = self.salary_min.data
        if field.data is not None and minimum is not None and field.data < minimum:
            raise ValidationError("Максимум не может быть меньше минимума")
