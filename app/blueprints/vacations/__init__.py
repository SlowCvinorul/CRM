from flask import Blueprint

vacations_bp = Blueprint("vacations", __name__)

from app.blueprints.vacations import routes  # noqa: E402,F401
