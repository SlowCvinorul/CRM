from flask_login import current_user

from app.extensions import db
from app.models import AuditLog


def log_action(action, entity_type, entity_id, details=None):
    user_id = current_user.id if current_user.is_authenticated else None
    log = AuditLog(
        user_id=user_id, action=action, entity_type=entity_type,
        entity_id=entity_id, details=details,
    )
    db.session.add(log)
    db.session.commit()
    return log
