from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length


class DepartmentForm(FlaskForm):
    name = StringField("Название", validators=[DataRequired(), Length(min=1, max=120)])
    description = TextAreaField("Описание", validators=[Length(max=500)])
    submit = SubmitField("Сохранить")
