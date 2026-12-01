"""Сводка для главной страницы (дашборд)."""
from flask import Blueprint, g, jsonify

from ..db import get_db, rows_to_list
from ..security import ALL_ROLES, ROLE_EMPLOYEE, roles_required

bp = Blueprint("stats", __name__, url_prefix="/api/stats")


@bp.get("/dashboard")
@roles_required(*ALL_ROLES)
def dashboard():
    db = get_db()
    scope, params = ("o.assignee_id = ?", [g.user["id"]]) if g.user["role"] == ROLE_EMPLOYEE else ("1=1", [])

    by_status = {r["status"]: r["cnt"] for r in db.execute(
        f"SELECT o.status, COUNT(*) AS cnt FROM orders o WHERE {scope} GROUP BY o.status", params)}
    overdue = db.execute(
        f"SELECT COUNT(*) FROM orders o WHERE {scope} AND o.due_date < date('now') "
        "AND o.status NOT IN ('done', 'cancelled')", params).fetchone()[0]
    revenue_month = db.execute(
        f"SELECT COALESCE(SUM(i.quantity * i.unit_price), 0) FROM orders o "
        f"JOIN order_items i ON i.order_id = o.id WHERE {scope} AND o.status = 'done' "
        "AND strftime('%Y-%m', o.updated_at) = strftime('%Y-%m', 'now')", params).fetchone()[0]
    per_day = rows_to_list(db.execute(
        f"SELECT date(o.created_at) AS day, COUNT(*) AS cnt FROM orders o WHERE {scope} "
        "AND date(o.created_at) >= date('now', '-13 days') GROUP BY day ORDER BY day", params))
    top_clients = rows_to_list(db.execute(
        f"SELECT c.id, c.name, COUNT(DISTINCT o.id) AS orders, "
        f"COALESCE(SUM(i.quantity * i.unit_price), 0) AS amount FROM orders o "
        f"JOIN clients c ON c.id = o.client_id LEFT JOIN order_items i ON i.order_id = o.id "
        f"WHERE {scope} GROUP BY c.id ORDER BY amount DESC LIMIT 5", params))
    recent = rows_to_list(db.execute(
        f"SELECT o.id, o.number, o.title, o.status, o.priority, o.created_at FROM orders o "
        f"WHERE {scope} ORDER BY o.created_at DESC, o.id DESC LIMIT 5", params))
    return jsonify({
        "by_status": by_status,
        "total": sum(by_status.values()),
        "overdue": overdue,
        "revenue_month": round(revenue_month, 2),
        "per_day": per_day,
        "top_clients": top_clients,
        "recent": recent,
    })
