"""Интеграционные тесты заявок: создание, расчёт сумм, жизненный цикл, видимость по ролям."""


def test_create_order_calculates_total_and_number(make_order):
    order = make_order()
    assert order["number"].startswith("BF-") and order["number"].endswith("00001")
    assert order["status"] == "new"
    assert order["total"] == 800 * 1 + 2500 * 2
    assert len(order["items"]) == 2
    assert order["allowed_statuses"] == ["cancelled", "in_progress"]


def test_price_is_fixed_at_order_time(client, admin, make_order):
    order = make_order()
    client.put("/api/services/1", json={"price": 9999}, headers=admin)
    again = client.get(f"/api/orders/{order['id']}", headers=admin).json
    assert again["total"] == order["total"]


def test_create_order_validation(client, manager):
    res = client.post("/api/orders", json={"client_id": 999, "title": "ok title", "due_date": "31.12.2026"},
                      headers=manager)
    assert res.status_code == 422
    assert "due_date" in res.json["error"]["details"]
    res = client.post("/api/orders", json={"client_id": 999, "title": "ok title"}, headers=manager)
    assert res.status_code == 422 and "client_id" in res.json["error"]["details"]


def test_duplicate_items_rejected(client, manager):
    res = client.post("/api/orders", json={"client_id": 1, "title": "Дубли", "items": [
        {"service_id": 1, "quantity": 1}, {"service_id": 1, "quantity": 2}]}, headers=manager)
    assert res.status_code == 422


def test_invalid_item_quantity(client, manager):
    res = client.post("/api/orders", json={"client_id": 1, "title": "Кол-во", "items": [
        {"service_id": 1, "quantity": 0}]}, headers=manager)
    assert res.status_code == 422 and "items[0]" in res.json["error"]["details"]


def test_order_creation_is_atomic(client, manager):
    res = client.post("/api/orders", json={"client_id": 1, "title": "Атомарность", "items": [
        {"service_id": 1, "quantity": 1}, {"service_id": 777, "quantity": 1}]}, headers=manager)
    assert res.status_code == 422
    assert client.get("/api/orders", headers=manager).json["total"] == 0


def test_update_order_and_items(client, manager, make_order):
    order = make_order()
    res = client.put(f"/api/orders/{order['id']}", json={
        "title": "Обновлённая тема", "priority": "urgent", "items": [{"service_id": 3, "quantity": 2}]},
        headers=manager)
    assert res.status_code == 200
    assert res.json["title"] == "Обновлённая тема" and res.json["priority"] == "urgent"
    assert res.json["total"] == 2000


def test_status_lifecycle_and_history(client, worker, manager, make_order):
    order = make_order()
    oid = order["id"]
    assert client.patch(f"/api/orders/{oid}/status", json={"status": "done"}, headers=worker).status_code == 409
    for st in ("in_progress", "waiting", "in_progress", "done"):
        res = client.patch(f"/api/orders/{oid}/status", json={"status": st, "comment": "ok"}, headers=worker)
        assert res.status_code == 200 and res.json["status"] == st
    # сотрудник не может возобновить выполненную, менеджер — может
    assert client.patch(f"/api/orders/{oid}/status", json={"status": "in_progress"}, headers=worker).status_code == 403
    assert client.patch(f"/api/orders/{oid}/status", json={"status": "in_progress"}, headers=manager).status_code == 200
    history = client.get(f"/api/orders/{oid}/history", headers=manager).json
    assert [h["action"] for h in history].count("status_changed") == 5
    assert history[-1]["action"] == "created"


def test_comments(client, worker, make_order):
    oid = make_order()["id"]
    assert client.post(f"/api/orders/{oid}/comments", json={"comment": ""}, headers=worker).status_code == 422
    assert client.post(f"/api/orders/{oid}/comments", json={"comment": "Выехал к клиенту"}, headers=worker).status_code == 201
    hist = client.get(f"/api/orders/{oid}/history", headers=worker).json
    assert hist[0]["comment"] == "Выехал к клиенту"


def test_employee_sees_only_assigned_orders(client, worker, worker2, make_order):
    mine = make_order(assignee_id=3)
    other = make_order(assignee_id=4)
    lst = client.get("/api/orders", headers=worker).json
    assert [o["id"] for o in lst["items"]] == [mine["id"]]
    assert client.get(f"/api/orders/{other['id']}", headers=worker).status_code == 404
    assert client.patch(f"/api/orders/{other['id']}/status", json={"status": "in_progress"},
                        headers=worker).status_code == 404
    assert client.get(f"/api/orders/{other['id']}", headers=worker2).status_code == 200


def test_employee_cannot_create_or_delete(client, worker, make_order):
    oid = make_order()["id"]
    assert client.post("/api/orders", json={"client_id": 1, "title": "Моя"}, headers=worker).status_code == 403
    assert client.delete(f"/api/orders/{oid}", headers=worker).status_code == 403


def test_only_admin_deletes_orders(client, admin, manager, make_order):
    oid = make_order()["id"]
    assert client.delete(f"/api/orders/{oid}", headers=manager).status_code == 403
    assert client.delete(f"/api/orders/{oid}", headers=admin).status_code == 204
    assert client.get(f"/api/orders/{oid}", headers=admin).status_code == 404


def test_filters_search_sort(client, manager, make_order):
    make_order(title="Ремонт ноутбука", priority="urgent")
    make_order(title="Заправка картриджа", priority="low", due_date="2020-01-01")
    make_order(title="Настройка сети", priority="high", assignee_id=4)
    assert client.get("/api/orders?q=ноутбук", headers=manager).json["total"] == 1
    assert client.get("/api/orders?priority=low", headers=manager).json["total"] == 1
    assert client.get("/api/orders?assignee_id=4", headers=manager).json["total"] == 1
    assert client.get("/api/orders?overdue=1", headers=manager).json["total"] == 1
    assert client.get("/api/orders?status=bogus", headers=manager).json["total"] == 3  # игнорируется
    by_prio = client.get("/api/orders?sort=-priority", headers=manager).json["items"]
    assert [o["priority"] for o in by_prio] == ["urgent", "high", "low"]


def test_dashboard_stats(client, manager, worker, make_order):
    a = make_order()
    make_order(assignee_id=4)
    client.patch(f"/api/orders/{a['id']}/status", json={"status": "in_progress"}, headers=worker)
    client.patch(f"/api/orders/{a['id']}/status", json={"status": "done"}, headers=worker)
    stats = client.get("/api/stats/dashboard", headers=manager).json
    assert stats["total"] == 2 and stats["by_status"] == {"done": 1, "new": 1}
    assert stats["revenue_month"] == a["total"]
    own = client.get("/api/stats/dashboard", headers=worker).json
    assert own["total"] == 1


def test_security_headers_and_api_404(client):
    res = client.get("/api/does-not-exist")
    assert res.status_code == 404 and res.json["error"]["message"]
    assert "default-src 'self'" in res.headers["Content-Security-Policy"]
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["X-Content-Type-Options"] == "nosniff"


def test_spa_fallback_serves_index(client):
    res = client.get("/orders/15")
    assert res.status_code == 200 and b'<div id="root">' in res.data
