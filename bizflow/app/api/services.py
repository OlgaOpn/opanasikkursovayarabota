"""Справочник услуг компании (прайс-лист)."""
from flask import Blueprint, jsonify, request

from ..db import get_db, row_to_dict, rows_to_list
from ..errors import ApiError
from ..security import ALL_ROLES, ROLE_ADMIN, roles_required
from ..validators import Field, validate

bp = Blueprint("services", __name__, url_prefix="/api/services")

SCHEMA = {
    "name": Field(required=True, min_len=2, max_len=200),
    "price": Field(type=float, required=True, min_value=0, max_value=10_000_000),
    "unit": Field(max_len=20, default="шт.", nullable=False),
    "is_active": Field(type=bool, default=True, nullable=False),
}


def _get(service_id: int) -> dict:
    row = get_db().execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()
    if row is None:
        raise ApiError(404, "Услуга не найдена", "not_found")
    return row_to_dict(row)


@bp.get("")
@roles_required(*ALL_ROLES)
def list_services():
    only_active = request.args.get("active") == "1"
    sql = "SELECT * FROM services" + (" WHERE is_active = 1" if only_active else "") + " ORDER BY name"
    return jsonify(rows_to_list(get_db().execute(sql).fetchall()))


@bp.post("")
@roles_required(ROLE_ADMIN)
def create_service():
    data = validate(request.get_json(silent=True), SCHEMA)
    db = get_db()
    cur = db.execute(
        "INSERT INTO services (name, price, unit, is_active) VALUES (?, ?, ?, ?)",
        (data["name"], data["price"], data.get("unit", "шт."), int(data.get("is_active", True))),
    )
    db.commit()
    return jsonify(_get(cur.lastrowid)), 201


@bp.put("/<int:service_id>")
@roles_required(ROLE_ADMIN)
def update_service(service_id: int):
    _get(service_id)
    data = validate(request.get_json(silent=True), SCHEMA, partial=True)
    if "is_active" in data:
        data["is_active"] = int(data["is_active"])
    if data:
        db = get_db()
        db.execute(f"UPDATE services SET {', '.join(f'{k} = ?' for k in data)} WHERE id = ?",
                   list(data.values()) + [service_id])
        db.commit()
    return jsonify(_get(service_id))


@bp.delete("/<int:service_id>")
@roles_required(ROLE_ADMIN)
def delete_service(service_id: int):
    _get(service_id)
    db = get_db()
    used = db.execute("SELECT 1 FROM order_items WHERE service_id = ? LIMIT 1", (service_id,)).fetchone()
    if used:
        raise ApiError(409, "Услуга используется в заявках — отключите её вместо удаления", "conflict")
    db.execute("DELETE FROM services WHERE id = ?", (service_id,))
    db.commit()
    return "", 204
