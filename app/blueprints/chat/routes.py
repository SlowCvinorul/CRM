from flask import redirect, render_template, request, url_for
from flask_login import current_user, login_required
from app.blueprints.chat import chat_bp
from app.extensions import db
from app.models import ChatMessage, User

def _users():
    return (
        User.query
        .filter(User.id != current_user.id)
        .order_by(User.full_name, User.username)
        .all()
    )

def _messages(recipient_id=None):
    query = db.select(ChatMessage)
    if recipient_id is None:
        query = query.where(ChatMessage.recipient_id.is_(None))
    else:
        query = query.where(((ChatMessage.sender_id == current_user.id) & (ChatMessage.recipient_id == recipient_id)) | ((ChatMessage.sender_id == recipient_id) & (ChatMessage.recipient_id == current_user.id)))
    return list(db.session.scalars(query.order_by(ChatMessage.created_at.asc()).limit(100)).all())

@chat_bp.get("")
@login_required
def index():
    return redirect(url_for("chat.general"))

@chat_bp.get("/general")
@login_required
def general():
    return render_template("chat/general.html", messages=_messages(), users=_users(), chat_title="Общий чат")

@chat_bp.get("/dialog/<int:user_id>")
@login_required
def dialog(user_id):
    user = db.session.get(User, user_id)
    if user is None or user.id == current_user.id:
        return redirect(url_for("chat.general"))
    return render_template("chat/dialog.html", messages=_messages(user.id), users=_users(), selected_user=user, chat_title=user.full_name or user.username)

@chat_bp.post("/send")
@login_required
def send():
    content = request.form.get("content", "").strip()
    raw = request.form.get("recipient_id", "").strip()
    recipient_id = int(raw) if raw.isdigit() else None
    if recipient_id == current_user.id or (recipient_id and db.session.get(User, recipient_id) is None):
        recipient_id = None
    if content:
        message = ChatMessage(sender_id=current_user.id, recipient_id=recipient_id, content=content)
        db.session.add(message)
        db.session.commit()
        if request.headers.get("HX-Request") == "true":
            return render_template("chat/_message.html", message=message)
    return redirect(url_for("chat.dialog", user_id=recipient_id) if recipient_id else url_for("chat.general"))
