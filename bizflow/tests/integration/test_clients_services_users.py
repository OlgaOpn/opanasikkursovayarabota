"""Интеграционные тесты CRUD клиентов, услуг и пользователей, проверка прав ролей."""
import pytest

NEW_CLIENT = {"name": "ООО «Василёк»", "client_type": "company", "inn": "7709876543",
              "phone": "+7 (495) 000-11-22", "email": "info@vasilek.ru"}


def test_client_crud_by_manager(client, manager):
    created = client.post("/api/clients", json=NEW_CLIENT, headers=manager)
    assert created.status_code == 201
    cid = created.json["id"]
    assert created.json["orders_count"] == 0

    got = client.get(f"/api/clients/{cid}", headers=manager)
    assert got.json["inn"] == "7709876543"

    upd = client.put(f"/api/clients/{cid}", json={"address": "г. Москва", "inn": None}, headers=manager)
    assert upd.status_code == 200 and upd.json["address"] == "г. Москва" and upd.json["inn"] is None

    assert client.delete(f"/api/clients/{cid}", headers=manager).status_code == 204
    assert client.get(f"/api/clients/{cid}", headers=manager).status_code == 404


def test_client_validation(client, manager):
    res = client.post("/api/clients", json={"name": "A", "inn": "123", "email": "bad"}, headers=manager)
    assert res.status_code == 422
    assert {"name", "inn", "email"} <= set(res.json["error"]["details"])


def test_client_unique_inn(client, manager):
    res = client.post("/api/clients", json={"name": "Другая", "inn": "7701234567"}, headers=manager)
    assert res.status_code == 409


def test_client_with_orders_cannot_be_deleted(client, manager, make_order):
    make_order()
    res = client.delete("/api/clients/1", headers=manager)
    assert res.status_code == 409


def test_employee_cannot_modify_clients(client, worker):
    assert client.get("/api/clients", headers=worker).status_code == 200
    assert client.post("/api/clients", json=NEW_CLIENT, headers=worker).status_code == 403
    assert client.put("/api/clients/1", json={"name": "X-X"}, headers=worker).status_code == 403
    assert client.delete("/api/clients/1", headers=worker).status_code == 403


def test_clients_search_and_pagination(client, manager):
    for i in range(12):
        client.post("/api/clients", json={"name": f"Клиент номер {i:02d}"}, headers=manager)
    page1 = client.get("/api/clients?q=номер&page_size=5&page=1", headers=manager).json
    assert page1["total"] == 12 and page1["pages"] == 3 and len(page1["items"]) == 5
    page3 = client.get("/api/clients?q=номер&page_size=5&page=3", headers=manager).json
    assert len(page3["items"]) == 2
    by_inn = client.get("/api/clients?q=770123", headers=manager).json
    assert by_inn["total"] == 1


def test_search_like_wildcards_are_literal(client, manager):
    client.post("/api/clients", json={"name": "Скидка 50% всем"}, headers=manager)
    res = client.get("/api/clients", query_string={"q": "%"}, headers=manager).json
    assert res["total"] == 1


@pytest.mark.parametrize("payload", [
    "' OR 1=1 --", "'; DROP TABLE clients; --", "\" OR \"\"=\"",
])
def test_sql_injection_in_search_is_harmless(client, manager, payload):
    res = client.get("/api/clients", query_string={"q": payload}, headers=manager)
    assert res.status_code == 200 and res.json["total"] == 0
    assert client.get("/api/clients", headers=manager).json["total"] == 1  # таблица цела


def test_sql_injection_in_sort_is_ignored(client, manager):
    res = client.get("/api/clients", query_string={"sort": "name; DROP TABLE clients"}, headers=manager)
    assert res.status_code == 200
    assert client.get("/api/clients", headers=manager).json["total"] == 1


def test_xss_payload_is_stored_as_plain_text(client, manager):
    payload = "<script>alert(1)</script>"
    res = client.post("/api/clients", json={"name": payload}, headers=manager)
    assert res.status_code == 201
    assert res.json["name"] == payload            # сервер хранит данные как есть,
    assert res.content_type == "application/json"  # отдаёт JSON, экранирование — на клиенте


def test_services_admin_only(client, admin, manager):
    assert client.post("/api/services", json={"name": "Новая", "price": 100}, headers=manager).status_code == 403
    created = client.post("/api/services", json={"name": "Настройка 1С", "price": 3000, "unit": "час"}, headers=admin)
    assert created.status_code == 201
    sid = created.json["id"]
    upd = client.put(f"/api/services/{sid}", json={"price": 3500, "is_active": False}, headers=admin)
    assert upd.json["price"] == 3500 and upd.json["is_active"] == 0
    active = client.get("/api/services?active=1", headers=manager).json
    assert sid not in [s["id"] for s in active]
    assert client.delete(f"/api/services/{sid}", headers=admin).status_code == 204


def test_service_negative_price_rejected(client, admin):
    res = client.post("/api/services", json={"name": "Ошибка", "price": -1}, headers=admin)
    assert res.status_code == 422


def test_service_used_in_order_cannot_be_deleted(client, admin, make_order):
    make_order()
    assert client.delete("/api/services/1", headers=admin).status_code == 409


def test_users_management(client, admin):
    res = client.post("/api/users", json={
        "email": "new.manager@test.ru", "password": "Manager123", "full_name": "Новый Менеджер", "role": "manager"},
        headers=admin)
    assert res.status_code == 201 and res.json["role"] == "manager"
    uid = res.json["id"]
    lst = client.get("/api/users?role=manager", headers=admin).json
    assert lst["total"] == 2
    upd = client.put(f"/api/users/{uid}", json={"role": "employee"}, headers=admin)
    assert upd.json["role"] == "employee"
    assert client.delete(f"/api/users/{uid}", headers=admin).status_code == 204


def test_admin_cannot_lock_or_delete_self(client, admin):
    assert client.put("/api/users/1", json={"is_active": False}, headers=admin).status_code == 409
    assert client.put("/api/users/1", json={"role": "employee"}, headers=admin).status_code == 409
    assert client.delete("/api/users/1", headers=admin).status_code == 409


def test_non_admin_cannot_manage_users(client, manager, worker):
    assert client.get("/api/users", headers=manager).status_code == 403
    assert client.get("/api/users/lookup", headers=manager).status_code == 200
    assert client.get("/api/users/lookup", headers=worker).status_code == 403
