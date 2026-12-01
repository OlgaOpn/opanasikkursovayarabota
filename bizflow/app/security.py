"""Безопасность: хеширование паролей, JWT-токены, проверка ролей, ограничение попыток входа."""
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import current_app, g, request
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .errors import ApiError

ROLE_ADMIN = "admin"
ROLE_MANAGER = "manager"
ROLE_EMPLOYEE = "employee"
ALL_ROLES = (ROLE_ADMIN, ROLE_MANAGER, ROLE_EMPLOYEE)


# ---------- Пароли ----------
def hash_password(password: str) -> str:
    """Хеш пароля с солью (алгоритм scrypt, реализация Werkzeug)."""
    return generate_password_hash(password, method="scrypt")


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


# ---------- JWT ----------
def create_token(user_id: int, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=current_app.config["JWT_TTL_MINUTES"]),
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise ApiError(401, "Срок действия сессии истёк, войдите снова", "token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise ApiError(401, "Недействительный токен авторизации", "invalid_token") from exc


def _current_user_from_request() -> dict:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise ApiError(401, "Требуется авторизация", "unauthorized")
    payload = decode_token(header[7:].strip())
    row = get_db().execute(
        "SELECT u.id, u.email, u.full_name, u.phone, u.is_active, r.code AS role "
        "FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id = ?",
        (int(payload["sub"]),),
    ).fetchone()
    if row is None or not row["is_active"]:
        raise ApiError(401, "Пользователь не найден или заблокирован", "unauthorized")
    return dict(row)


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        g.user = _current_user_from_request()
        return view(*args, **kwargs)

    return wrapper


def roles_required(*roles: str):
    """Декоратор: доступ только для перечисленных ролей (RBAC)."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            g.user = _current_user_from_request()
            if g.user["role"] not in roles:
                raise ApiError(403, "Недостаточно прав для выполнения операции", "forbidden")
            return view(*args, **kwargs)

        return wrapper

    return decorator


# ---------- Ограничение перебора паролей ----------
class LoginRateLimiter:
    """Не более `limit` неудачных попыток входа за `window` секунд с одного IP."""

    def __init__(self, limit: int = 5, window: int = 60):
        self.limit = limit
        self.window = window
        self._attempts: dict[str, deque] = defaultdict(deque)

    def _cleanup(self, key: str, now: float) -> deque:
        q = self._attempts[key]
        while q and now - q[0] > self.window:
            q.popleft()
        return q

    def is_blocked(self, key: str) -> bool:
        return len(self._cleanup(key, time.monotonic())) >= self.limit

    def register_failure(self, key: str) -> None:
        now = time.monotonic()
        self._cleanup(key, now).append(now)

    def reset(self, key: str) -> None:
        self._attempts.pop(key, None)


login_limiter = LoginRateLimiter()


def apply_security_headers(response):
    """Заголовки защиты от XSS, clickjacking и MIME-sniffing."""
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "object-src 'none'; frame-ancestors 'none'; base-uri 'self'",
    )
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response
