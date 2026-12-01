"""CRUD клиентов компании с поиском, фильтрацией, сортировкой и пагинацией."""
from flask import Blueprint, g, jsonify, request

from ..db import get_db, row_to_dict, rows_to_list
from ..errors import ApiError
from ..security import ALL_ROLES, ROLE_ADMIN, ROLE_MANAGER, roles_required
from ..validators import EMAIL_RE, INN_RE, PHONE_RE, Field, escape_like, validate
from .common import get_pagination, paginated, sort_clause

bp = Blueprint("clients", __name__, url_prefix="/api/clients")

SCHEMA = {
    "name": Field(required=True, min_len=2, max_len=200),
    "client_type": Field(choices=("company", "person"), default="company", nullable=False),
    "inn": Field(pattern=INN_RE, pattern_msg="ИНН должен содержать 10 или 12 цифр"),
    "phone": Field(max_len=20, pattern=PHONE_RE, pattern_msg="Некорректный номер телефона"),
    "email": Field(max_len=120, pattern=EMAIL_RE, pattern_msg="Некорректный e-mail"),
    "address": Field(max_len=300),
    "note": Field(max_len=2000),
}

SELECT = (
    "SELECT c.*, (SELECT COUNT(*) FROM orders o WHERE o.client_id = c.id) AS orders_count "
    "FROM clients c"
)


def _get_client(client_id: int) -> dict:
    row = get_db().execute(f"{SELECT} WHERE c.id = ?", (client_id,)).fetchone()
    if row is None:
        raise ApiError(404, "Клиент не найден", "not_found")
    return row_to_dict(row)


@bp.get("")
@roles_required(*ALL_ROLES)
def list_clients():
    page, size = get_pagination()
    where, params = ["1=1"], []
    if q := request.args.get("q", "").strip():
        like = f"%{escape_like(q)}%"
        where.append("(c.name LIKE ? ESCAPE '\\' OR c.inn LIKE ? ESCAPE '\\' "
                     "OR c.phone LIKE ? ESCAPE '\\' OR c.email LIKE ? ESCAPE '\\')")
        params += [like] * 4
    if ctype := request.args.get("client_type"):
        where.append("c.client_type = ?")
        params.append(ctype)
    where_sql = " AND ".join(where)
    order = sort_clause({"name": "c.name COLLATE NOCASE", "created": "c.created_at", "orders": "orders_count"}, "name")
    db = get_db()
    total = db.execute(f"SELECT COUNT(*) FROM clients c WHERE {where_sql}", params).fetchone()[0]
    rows = db.execute(
        f"{SELECT} WHERE {where_sql} ORDER BY {order} LIMIT ? OFFSET ?",
        params + [size, (page - 1) * size],
    ).fetchall()
    return jsonify(paginated(rows_to_list(rows), total, page, size))


@bp.post("")
@roles_required(ROLE_ADMIN, ROLE_MANAGER)
def create_client():
    data = validate(request.get_json(silent=True), SCHEMA)
    db = get_db()
    cur = db.execute(
        "INSERT INTO clients (name, client_type, inn, phone, email, address, note, created_by) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (data["name"], data.get("client_type", "company"), data.get("inn"), data.get("phone"),
         data.get("email"), data.get("address"), data.get("note"), g.user["id"]),
    )
    db.commit()
    return jsonify(_get_client(cur.lastrowid)), 201


@bp.get("/<int:client_id>")
@roles_required(*ALL_ROLES)
def get_client(client_id: int):
    return jsonify(_get_client(client_id))


@bp.put("/<int:client_id>")
@roles_required(ROLE_ADMIN, ROLE_MANAGER)
def update_client(client_id: int):
    _get_client(client_id)
    data = validate(request.get_json(silent=True), SCHEMA, partial=True)
    if data:
        cols = ", ".join(f"{k} = ?" for k in data)
        db = get_db()
        db.execute(f"UPDATE clients SET {cols} WHERE id = ?", list(data.values()) + [client_id])
        db.commit()
    return jsonify(_get_client(client_id))


@bp.delete("/<int:client_id>")
@roles_required(ROLE_ADMIN, ROLE_MANAGER)
def delete_client(client_id: int):
    client = _get_client(client_id)
    if client["orders_count"]:
        raise ApiError(409, "Нельзя удалить клиента, у которого есть заявки", "conflict")
    db = get_db()
    db.execute("DELETE FROM clients WHERE id = ?", (client_id,))
    db.commit()
    return "", 204
