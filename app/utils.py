import secrets
import string
from functools import wraps

from flask import abort, redirect, url_for
from flask_login import current_user
from app.extensions import db
from app.models import User


_TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _transliterate(value: str) -> str:
    return "".join(_TRANSLIT.get(char, char) for char in value.lower())


def generate_login(full_name: str) -> str:
    parts = [part for part in full_name.strip().split() if part]
    if not parts:
        base = "user"
    else:
        surname = _transliterate(parts[0])
        initials = "".join(_transliterate(part)[0] for part in parts[1:] if _transliterate(part))
        if len(parts) == 2 and initials:
            initials *= 2  # Формат из задания: Иванов Иван -> ivanov_ii.
        base = f"{surname}_{initials}" if initials else surname
    base = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in base)
    candidate = base
    suffix = 2
    while db.session.scalar(db.select(User.id).where(User.username == candidate)) is not None:
        candidate = f"{base}_{suffix}"
        suffix += 1
    return candidate


def generate_temp_password() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))


def role_required(*roles):
    """Require authentication and one of the supplied application roles."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("auth.login"))
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator
