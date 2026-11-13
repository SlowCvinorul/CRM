from flask_wtf import FlaskForm
from wtforms import BooleanField, StringField, SubmitField
from wtforms.validators import DataRequired, Length


class PaymentTypeForm(FlaskForm):
    name = StringField("Название", validators=[DataRequired(), Length(max=100)])
    is_income = BooleanField("Начисление", default=True)
    is_ndfl = BooleanField("Облагается НДФЛ", default=True)
    submit = SubmitField("Сохранить")
