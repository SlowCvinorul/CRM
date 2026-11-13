from flask import Blueprint

knowledge_bp = Blueprint("knowledge", __name__)

from app.blueprints.knowledge import routes  # noqa: E402,F401
