"""Управление пользователями (администратор) и справочник исполнителей."""
from flask import Blueprint, g, jsonify, request

from ..db import get_db, row_to_dict, rows_to_list
from ..errors import ApiError
from ..security import ALL_ROLES, ROLE_ADMIN, ROLE_MANAGER, hash_password, roles_required
from ..validators import EMAIL_RE, PHONE_RE, Field, escape_like, validate, validate_password
from .common import get_pagination, paginated, sort_clause

bp = Blueprint("users", __name__, url_prefix="/api/users")

USER_FIELDS = (
    "u.id, u.email, u.full_name, u.phone, u.is_active, u.created_at, r.code AS role, r.name AS role_name"
)

CREATE_SCHEMA = {
    "email": Field(required=True, max_len=120, pattern=EMAIL_RE, pattern_msg="Некорректный e-mail"),
    "password": Field(required=True, max_len=128, custom=validate_password),
    "full_name": Field(required=True, min_len=2, max_len=120),
    "phone": Field(max_len=20, pattern=PHONE_RE, pattern_msg="Некорректный номер телефона"),
    "role": Field(required=True, choices=ALL_ROLES),
    "is_active": Field(type=bool, default=True),
}

UPDATE_SCHEMA = {
    "email": Field(max_len=120, pattern=EMAIL_RE, pattern_msg="Некорректный e-mail", nullable=False),
    "password": Field(max_len=128, custom=validate_password),
    "full_name": Field(min_len=2, max_len=120, nullable=False),
    "phone": Field(max_len=20, pattern=PHONE_RE, pattern_msg="Некорректный номер телефона"),
    "role": Field(choices=ALL_ROLES, nullable=False),
    "is_active": Field(type=bool, nullable=False),
}


def _get_user(user_id: int) -> dict:
    row = get_db().execute(
        f"SELECT {USER_FIELDS} FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id = ?", (user_id,)
    ).fetchone()
    if row is None:
        raise ApiError(404, "Пользователь не найден", "not_found")
    return row_to_dict(row)


@bp.get("")
@roles_required(ROLE_ADMIN)
def list_users():
    page, size = get_pagination()
    where, params = ["1=1"], []
    if q := request.args.get("q", "").strip():
        where.append("(u.full_name LIKE ? ESCAPE '\\' OR u.email LIKE ? ESCAPE '\\')")
        like = f"%{escape_like(q)}%"
        params += [like, like]
    if role := request.args.get("role"):
        where.append("r.code = ?")
        params.append(role)
    if (active := request.args.get("is_active")) in ("0", "1"):
        where.append("u.is_active = ?")
        params.append(int(active))
    where_sql = " AND ".join(where)
    order = sort_clause({"name": "u.full_name", "created": "u.created_at", "email": "u.email"}, "name")
    db = get_db()
    total = db.execute(
        f"SELECT COUNT(*) FROM users u JOIN roles r ON r.id = u.role_id WHERE {where_sql}", params
    ).fetchone()[0]
    rows = db.execute(
        f"SELECT {USER_FIELDS} FROM users u JOIN roles r ON r.id = u.role_id "
        f"WHERE {where_sql} ORDER BY {order} LIMIT ? OFFSET ?",
        params + [size, (page - 1) * size],
    ).fetchall()
    return jsonify(paginated(rows_to_list(rows), total, page, size))


@bp.get("/lookup")
@roles_required(ROLE_ADMIN, ROLE_MANAGER)
def lookup():
    """Краткий список активных пользователей для выпадающего списка «Исполнитель»."""
    rows = get_db().execute(
        "SELECT u.id, u.full_name, r.code AS role FROM users u JOIN roles r ON r.id = u.role_id "
        "WHERE u.is_active = 1 ORDER BY u.full_name"
    ).fetchall()
    return jsonify(rows_to_list(rows))


@bp.post("")
@roles_required(ROLE_ADMIN)
def create_user():
    data = validate(request.get_json(silent=True), CREATE_SCHEMA)
    db = get_db()
    cur = db.execute(
        "INSERT INTO users (email, password_hash, full_name, phone, role_id, is_active) "
        "VALUES (?, ?, ?, ?, (SELECT id FROM roles WHERE code = ?), ?)",
        (data["email"].lower(), hash_password(data["password"]), data["full_name"],
         data.get("phone"), data["role"], int(data.get("is_active", True))),
    )
    db.commit()
    return jsonify(_get_user(cur.lastrowid)), 201


@bp.get("/<int:user_id>")
@roles_required(ROLE_ADMIN)
def get_user(user_id: int):
    return jsonify(_get_user(user_id))


@bp.put("/<int:user_id>")
@roles_required(ROLE_ADMIN)
def update_user(user_id: int):
    _get_user(user_id)
    data = validate(request.get_json(silent=True), UPDATE_SCHEMA, partial=True)
    if user_id == g.user["id"] and (data.get("is_active") is False or data.get("role", ROLE_ADMIN) != ROLE_ADMIN):
        raise ApiError(409, "Нельзя заблокировать себя или снять с себя роль администратора", "conflict")
    sets, params = [], []
    if "email" in data:
        sets.append("email = ?"); params.append(data["email"].lower())
    if data.get("password"):
        sets.append("password_hash = ?"); params.append(hash_password(data["password"]))
    if "full_name" in data:
        sets.append("full_name = ?"); params.append(data["full_name"])
    if "phone" in data:
        sets.append("phone = ?"); params.append(data["phone"])
    if "role" in data:
        sets.append("role_id = (SELECT id FROM roles WHERE code = ?)"); params.append(data["role"])
    if "is_active" in data:
        sets.append("is_active = ?"); params.append(int(data["is_active"]))
    if sets:
        db = get_db()
        db.execute(f"UPDATE users SET {', '.join(sets)} WHERE id = ?", params + [user_id])
        db.commit()
    return jsonify(_get_user(user_id))


@bp.delete("/<int:user_id>")
@roles_required(ROLE_ADMIN)
def delete_user(user_id: int):
    _get_user(user_id)
    if user_id == g.user["id"]:
        raise ApiError(409, "Нельзя удалить собственную учётную запись", "conflict")
    db = get_db()
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()
    return "", 204
