from datetime import datetime, time

from flask import render_template, request
from sqlalchemy.orm import joinedload

from app.blueprints.audit import audit_bp
from app.extensions import db
from app.constants import ACTION_RU, ENTITY_TYPES_RU
from app.models import AuditLog, User
from app.utils import role_required


@audit_bp.get("/")
@audit_bp.get("")
@role_required("admin", "hr")
def list_logs():
    filters = {
        "user_id": request.args.get("user_id", "").strip(),
        "entity_type": request.args.get("entity_type", "").strip(),
        "date_from": request.args.get("date_from", "").strip(),
        "date_to": request.args.get("date_to", "").strip(),
    }
    query = db.select(AuditLog).options(joinedload(AuditLog.user))
    if filters["user_id"].isdigit():
        query = query.where(AuditLog.user_id == int(filters["user_id"]))
    if filters["entity_type"]:
        query = query.where(AuditLog.entity_type == filters["entity_type"])
    try:
        date_from = datetime.strptime(filters["date_from"], "%Y-%m-%d").date() if filters["date_from"] else None
        date_to = datetime.strptime(filters["date_to"], "%Y-%m-%d").date() if filters["date_to"] else None
        if date_from:
            query = query.where(AuditLog.created_at >= datetime.combine(date_from, time.min))
        if date_to:
            query = query.where(AuditLog.created_at <= datetime.combine(date_to, time.max))
    except ValueError:
        date_from = date_to = None
    pagination = db.paginate(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()),
        page=max(request.args.get("page", 1, type=int), 1), per_page=20, error_out=False,
    )
    users = db.session.scalars(db.select(User).order_by(User.full_name, User.username)).all()
    entity_types = db.session.scalars(db.select(AuditLog.entity_type).distinct().order_by(AuditLog.entity_type)).all()
    return render_template(
        "audit/list.html", logs=pagination.items, pagination=pagination,
        users=users, entity_types=entity_types, current_filters=filters,
        ENTITY_TYPES_RU=ENTITY_TYPES_RU, ACTION_RU=ACTION_RU,
    )
