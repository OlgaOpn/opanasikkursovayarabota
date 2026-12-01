"""Аутентификация: регистрация, вход, профиль текущего пользователя."""
from flask import Blueprint, g, jsonify, request

from ..db import get_db
from ..errors import ApiError
from ..security import (create_token, hash_password, login_limiter, login_required,
                        verify_password)
from ..validators import EMAIL_RE, PHONE_RE, Field, validate, validate_password

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

REGISTER_SCHEMA = {
    "email": Field(required=True, max_len=120, pattern=EMAIL_RE, pattern_msg="Некорректный e-mail"),
    "password": Field(required=True, max_len=128, custom=validate_password),
    "full_name": Field(required=True, min_len=2, max_len=120),
    "phone": Field(max_len=20, pattern=PHONE_RE, pattern_msg="Некорректный номер телефона"),
}

LOGIN_SCHEMA = {
    "email": Field(required=True, max_len=120),
    "password": Field(required=True, max_len=128),
}

PROFILE_SCHEMA = {
    "full_name": Field(min_len=2, max_len=120, nullable=False),
    "phone": Field(max_len=20, pattern=PHONE_RE, pattern_msg="Некорректный номер телефона"),
    "current_password": Field(max_len=128),
    "new_password": Field(max_len=128, custom=validate_password),
}


def _user_payload(user_id: int) -> dict:
    row = get_db().execute(
        "SELECT u.id, u.email, u.full_name, u.phone, r.code AS role, r.name AS role_name, "
        "u.created_at FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id = ?",
        (user_id,),
    ).fetchone()
    return dict(row)


@bp.post("/register")
def register():
    """Регистрация гостя. Новый пользователь получает роль «Сотрудник»."""
    data = validate(request.get_json(silent=True), REGISTER_SCHEMA)
    db = get_db()
    exists = db.execute("SELECT 1 FROM users WHERE email = ?", (data["email"],)).fetchone()
    if exists:
        raise ApiError(409, "Пользователь с таким e-mail уже зарегистрирован", "conflict")
    cur = db.execute(
        "INSERT INTO users (email, password_hash, full_name, phone, role_id) "
        "VALUES (?, ?, ?, ?, (SELECT id FROM roles WHERE code = 'employee'))",
        (data["email"].lower(), hash_password(data["password"]), data["full_name"], data.get("phone")),
    )
    db.commit()
    user = _user_payload(cur.lastrowid)
    return jsonify({"token": create_token(user["id"], user["role"]), "user": user}), 201


@bp.post("/login")
def login():
    ip = request.remote_addr or "unknown"
    if login_limiter.is_blocked(ip):
        raise ApiError(429, "Слишком много неудачных попыток. Повторите через минуту", "too_many_requests")
    data = validate(request.get_json(silent=True), LOGIN_SCHEMA)
    row = get_db().execute(
        "SELECT u.id, u.password_hash, u.is_active, r.code AS role "
        "FROM users u JOIN roles r ON r.id = u.role_id WHERE u.email = ?",
        (data["email"].lower(),),
    ).fetchone()
    if row is None or not verify_password(row["password_hash"], data["password"]):
        login_limiter.register_failure(ip)
        raise ApiError(401, "Неверный e-mail или пароль", "invalid_credentials")
    if not row["is_active"]:
        raise ApiError(403, "Учётная запись заблокирована администратором", "account_disabled")
    login_limiter.reset(ip)
    return jsonify({"token": create_token(row["id"], row["role"]), "user": _user_payload(row["id"])})


@bp.get("/me")
@login_required
def me():
    return jsonify(_user_payload(g.user["id"]))


@bp.put("/me")
@login_required
def update_me():
    data = validate(request.get_json(silent=True), PROFILE_SCHEMA, partial=True)
    db = get_db()
    if data.get("new_password"):
        row = db.execute("SELECT password_hash FROM users WHERE id = ?", (g.user["id"],)).fetchone()
        if not data.get("current_password") or not verify_password(row["password_hash"], data["current_password"]):
            raise ApiError(422, "Ошибка валидации данных", "validation_error",
                           {"current_password": "Текущий пароль указан неверно"})
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                   (hash_password(data["new_password"]), g.user["id"]))
    if "full_name" in data:
        db.execute("UPDATE users SET full_name = ? WHERE id = ?", (data["full_name"], g.user["id"]))
    if "phone" in data:
        db.execute("UPDATE users SET phone = ? WHERE id = ?", (data["phone"], g.user["id"]))
    db.commit()
    return jsonify(_user_payload(g.user["id"]))
