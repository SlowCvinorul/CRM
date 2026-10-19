from flask import Blueprint

timesheets_bp = Blueprint("timesheets", __name__)

from app.blueprints.timesheets import routes  # noqa: E402,F401
