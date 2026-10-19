from flask_wtf import FlaskForm


class DeleteForm(FlaskForm):
    """Форма для безопасных POST-действий без дополнительных полей."""
