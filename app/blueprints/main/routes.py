from flask import current_app, render_template
from flask_login import login_required

from app.blueprints.main import main_bp


@main_bp.get("/")
@login_required
def index():
    return render_template(
        "main/index.html",
        application_name=current_app.config["APPLICATION_NAME"],
        application_version=current_app.config["APPLICATION_VERSION"],
        application_company=current_app.config["APPLICATION_COMPANY"],
        application_year=current_app.config["APPLICATION_YEAR"],
    )
