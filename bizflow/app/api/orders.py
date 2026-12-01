"""Заявки (заказы) клиентов: CRUD, позиции, смена статуса, история изменений."""
from datetime import datetime

from flask import Blueprint, g, jsonify, request

from ..db import get_db, rows_to_list
from ..errors import ApiError, ValidationError
from ..security import ALL_ROLES, ROLE_ADMIN, ROLE_EMPLOYEE, ROLE_MANAGER, roles_required
from ..validators import Field, escape_like, is_valid_date, validate
from .common import get_pagination, paginated, sort_clause

bp = Blueprint("orders", __name__, url_prefix="/api/orders")

STATUSES = ("new", "in_progress", "waiting", "done", "cancelled")
PRIORITIES = ("low", "normal", "high", "urgent")

# Допустимые переходы статусов (конечный автомат жизненного цикла заявки)
TRANSITIONS = {
    "new": {"in_progress", "cancelled"},
    "in_progress": {"waiting", "done", "cancelled"},
    "waiting": {"in_progress", "cancelled"},
    "done": {"in_progress"},
    "cancelled": {"new"},
}

ORDER_SCHEMA = {
    "client_id": Field(type=int, required=True, min_value=1),
    "assignee_id": Field(type=int, min_value=1),
    "title": Field(required=True, min_len=3, max_len=200),
    "description": Field(max_len=5000),
    "priority": Field(choices=PRIORITIES, default="normal", nullable=False),
    "due_date": Field(custom=is_valid_date),
    "items": Field(type=list),
}

ITEM_SCHEMA = {
    "service_id": Field(type=int, required=True, min_value=1),
    "quantity": Field(type=int, required=True, min_value=1, max_value=10_000),
}

STATUS_SCHEMA = {
    "status": Field(required=True, choices=STATUSES),
    "comment": Field(max_len=1000),
}

COMMENT_SCHEMA = {"comment": Field(required=True, min_len=1, max_len=1000)}

LIST_SELECT = """
SELECT o.id, o.number, o.title, o.status, o.priority, o.due_date, o.created_at, o.updated_at,{extra}
       o.client_id, c.name AS client_name,
       o.assignee_id, a.full_name AS assignee_name,
       COALESCE((SELECT SUM(i.quantity * i.unit_price) FROM order_items i WHERE i.order_id = o.id), 0) AS total
FROM orders o
JOIN clients c ON c.id = o.client_id
LEFT JOIN users a ON a.id = o.assignee_id
"""


def _scope_sql() -> tuple[str, list]:
    """Сотрудник видит только назначенные ему заявки."""
    if g.user["role"] == ROLE_EMPLOYEE:
        return "o.assignee_id = ?", [g.user["id"]]
    return "1=1", []


def _get_order(order_id: int) -> dict:
    scope, params = _scope_sql()
    db = get_db()
    row = db.execute(
        LIST_SELECT.format(extra=" o.description, o.created_by,") + f" WHERE o.id = ? AND {scope}",
        [order_id] + params,
    ).fetchone()
    if row is None:
        raise ApiError(404, "Заявка не найдена", "not_found")
    order = dict(row)
    order["items"] = rows_to_list(db.execute(
        "SELECT i.id, i.service_id, s.name AS service_name, s.unit, i.quantity, i.unit_price, "
        "i.quantity * i.unit_price AS amount FROM order_items i "
        "JOIN services s ON s.id = i.service_id WHERE i.order_id = ? ORDER BY i.id",
        (order_id,),
    ).fetchall())
    order["allowed_statuses"] = sorted(TRANSITIONS[order["status"]])
    return order


def _validate_items(raw_items) -> list[dict]:
    if raw_items is None:
        return []
    items, errors, seen = [], {}, set()
    for idx, raw in enumerate(raw_items):
        try:
            item = validate(raw, ITEM_SCHEMA)
        except ValidationError as err:
            errors[f"items[{idx}]"] = err.details
            continue
        if item["service_id"] in seen:
            errors[f"items[{idx}]"] = {"service_id": "Услуга уже добавлена в заявку"}
            continue
        seen.add(item["service_id"])
        items.append(item)
    if errors:
        raise ValidationError(errors)
    return items


def _check_refs(data: dict) -> None:
    db = get_db()
    errors = {}
    if "client_id" in data and not db.execute("SELECT 1 FROM clients WHERE id = ?", (data["client_id"],)).fetchone():
        errors["client_id"] = "Клиент не найден"
    if data.get("assignee_id") and not db.execute(
        "SELECT 1 FROM users WHERE id = ? AND is_active = 1", (data["assignee_id"],)
    ).fetchone():
        errors["assignee_id"] = "Исполнитель не найден или заблокирован"
    if errors:
        raise ValidationError(errors)


def _save_items(order_id: int, items: list[dict]) -> None:
    db = get_db()
    db.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
    for item in items:
        service = db.execute("SELECT price, is_active FROM services WHERE id = ?", (item["service_id"],)).fetchone()
        if service is None or not service["is_active"]:
            raise ValidationError({"items": f"Услуга #{item['service_id']} не найдена или отключена"})
        # Цена фиксируется на момент оформления — изменения прайса не меняют старые заявки
        db.execute(
            "INSERT INTO order_items (order_id, service_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
            (order_id, item["service_id"], item["quantity"], service["price"]),
        )


def _log(order_id: int, action: str, old=None, new=None, comment=None) -> None:
    get_db().execute(
        "INSERT INTO order_history (order_id, user_id, action, old_status, new_status, comment) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (order_id, g.user["id"], action, old, new, comment),
    )


@bp.get("")
@roles_required(*ALL_ROLES)
def list_orders():
    page, size = get_pagination()
    scope, params = _scope_sql()
    where = [scope]
    args = request.args
    if q := args.get("q", "").strip():
        like = f"%{escape_like(q)}%"
        where.append("(o.number LIKE ? ESCAPE '\\' OR o.title LIKE ? ESCAPE '\\' OR c.name LIKE ? ESCAPE '\\')")
        params += [like] * 3
    if (status := args.get("status")) in STATUSES:
        where.append("o.status = ?"); params.append(status)
    if (priority := args.get("priority")) in PRIORITIES:
        where.append("o.priority = ?"); params.append(priority)
    if (assignee := args.get("assignee_id", "")).isdigit():
        where.append("o.assignee_id = ?"); params.append(int(assignee))
    if (client := args.get("client_id", "")).isdigit():
        where.append("o.client_id = ?"); params.append(int(client))
    if (d_from := args.get("date_from")) and not is_valid_date(d_from):
        where.append("date(o.created_at) >= ?"); params.append(d_from)
    if (d_to := args.get("date_to")) and not is_valid_date(d_to):
        where.append("date(o.created_at) <= ?"); params.append(d_to)
    if args.get("overdue") == "1":
        where.append("o.due_date < date('now') AND o.status NOT IN ('done', 'cancelled')")
    where_sql = " AND ".join(where)
    order = sort_clause({
        "created": "o.created_at", "due": "o.due_date", "number": "o.number",
        "priority": "CASE o.priority WHEN 'urgent' THEN 4 WHEN 'high' THEN 3 WHEN 'normal' THEN 2 ELSE 1 END",
        "total": "total", "status": "o.status",
    }, "-created")
    db = get_db()
    total = db.execute(
        f"SELECT COUNT(*) FROM orders o JOIN clients c ON c.id = o.client_id WHERE {where_sql}", params
    ).fetchone()[0]
    rows = db.execute(
        LIST_SELECT.format(extra="") + f" WHERE {where_sql} ORDER BY {order}, o.id DESC LIMIT ? OFFSET ?",
        params + [size, (page - 1) * size],
    ).fetchall()
    return jsonify(paginated(rows_to_list(rows), total, page, size))


@bp.post("")
@roles_required(ROLE_ADMIN, ROLE_MANAGER)
def create_order():
    data = validate(request.get_json(silent=True), ORDER_SCHEMA)
    items = _validate_items(data.pop("items", None))
    _check_refs(data)
    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO orders (number, client_id, assignee_id, title, description, priority, due_date, created_by) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("tmp-" + datetime.now().strftime("%f"), data["client_id"], data.get("assignee_id"), data["title"],
             data.get("description"), data.get("priority", "normal"), data.get("due_date"), g.user["id"]),
        )
        order_id = cur.lastrowid
        number = f"BF-{datetime.now().year}-{order_id:05d}"
        db.execute("UPDATE orders SET number = ? WHERE id = ?", (number, order_id))
        _save_items(order_id, items)
        _log(order_id, "created", None, "new")
        db.commit()
    except Exception:
        db.rollback()  # транзакция: заявка и позиции сохраняются атомарно
        raise
    return jsonify(_get_order(order_id)), 201


@bp.get("/<int:order_id>")
@roles_required(*ALL_ROLES)
def get_order(order_id: int):
    return jsonify(_get_order(order_id))


@bp.put("/<int:order_id>")
@roles_required(ROLE_ADMIN, ROLE_MANAGER)
def update_order(order_id: int):
    _get_order(order_id)
    data = validate(request.get_json(silent=True), ORDER_SCHEMA, partial=True)
    items = data.pop("items", None)
    items = _validate_items(items) if items is not None else None
    _check_refs(data)
    db = get_db()
    try:
        if data:
            db.execute(f"UPDATE orders SET {', '.join(f'{k} = ?' for k in data)} WHERE id = ?",
                       list(data.values()) + [order_id])
        if items is not None:
            _save_items(order_id, items)
        _log(order_id, "updated")
        db.commit()
    except Exception:
        db.rollback()
        raise
    return jsonify(_get_order(order_id))


@bp.patch("/<int:order_id>/status")
@roles_required(*ALL_ROLES)
def change_status(order_id: int):
    order = _get_order(order_id)  # сотрудник получит 404 для чужой заявки
    data = validate(request.get_json(silent=True), STATUS_SCHEMA)
    new = data["status"]
    if new not in TRANSITIONS[order["status"]]:
        raise ApiError(409, f"Переход из статуса «{order['status']}» в «{new}» недопустим", "invalid_transition")
    if order["status"] == "done" and g.user["role"] == ROLE_EMPLOYEE:
        raise ApiError(403, "Возобновить выполненную заявку может только менеджер", "forbidden")
    db = get_db()
    db.execute("UPDATE orders SET status = ? WHERE id = ?", (new, order_id))
    _log(order_id, "status_changed", order["status"], new, data.get("comment"))
    db.commit()
    return jsonify(_get_order(order_id))


@bp.get("/<int:order_id>/history")
@roles_required(*ALL_ROLES)
def history(order_id: int):
    _get_order(order_id)
    rows = get_db().execute(
        "SELECT h.id, h.action, h.old_status, h.new_status, h.comment, h.created_at, "
        "u.full_name AS user_name FROM order_history h LEFT JOIN users u ON u.id = h.user_id "
        "WHERE h.order_id = ? ORDER BY h.created_at DESC, h.id DESC",
        (order_id,),
    ).fetchall()
    return jsonify(rows_to_list(rows))


@bp.post("/<int:order_id>/comments")
@roles_required(*ALL_ROLES)
def add_comment(order_id: int):
    _get_order(order_id)
    data = validate(request.get_json(silent=True), COMMENT_SCHEMA)
    db = get_db()
    _log(order_id, "comment", comment=data["comment"])
    db.commit()
    return jsonify({"ok": True}), 201


@bp.delete("/<int:order_id>")
@roles_required(ROLE_ADMIN)
def delete_order(order_id: int):
    _get_order(order_id)
    db = get_db()
    db.execute("DELETE FROM orders WHERE id = ?", (order_id,))
    db.commit()
    return "", 204
