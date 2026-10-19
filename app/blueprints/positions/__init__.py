from flask import Blueprint

positions_bp = Blueprint("positions", __name__)

from app.blueprints.positions import routes  # noqa: E402,F401
