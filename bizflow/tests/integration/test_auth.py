"""Интеграционные тесты аутентификации и профиля."""


def test_register_creates_employee_and_returns_token(client):
    res = client.post("/api/auth/register", json={
        "email": "New@Test.ru", "password": "Qwerty123", "full_name": "Новый Сотрудник"})
    assert res.status_code == 201
    assert res.json["user"]["role"] == "employee"
    assert res.json["user"]["email"] == "new@test.ru"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {res.json['token']}"})
    assert me.status_code == 200 and me.json["full_name"] == "Новый Сотрудник"


def test_register_duplicate_email(client):
    res = client.post("/api/auth/register", json={
        "email": "ADMIN@test.ru", "password": "Qwerty123", "full_name": "Дубликат"})
    assert res.status_code == 409


def test_register_validation_errors(client):
    res = client.post("/api/auth/register", json={"email": "bad", "password": "123", "full_name": ""})
    assert res.status_code == 422
    assert set(res.json["error"]["details"]) == {"email", "password", "full_name"}


def test_register_cannot_choose_role(client):
    res = client.post("/api/auth/register", json={
        "email": "hacker@test.ru", "password": "Qwerty123", "full_name": "Хакер", "role": "admin"})
    assert res.status_code == 201
    assert res.json["user"]["role"] == "employee"


def test_login_wrong_password(client):
    res = client.post("/api/auth/login", json={"email": "admin@test.ru", "password": "wrong"})
    assert res.status_code == 401
    assert res.json["error"]["code"] == "invalid_credentials"


def test_login_bruteforce_is_limited(client):
    for _ in range(5):
        client.post("/api/auth/login", json={"email": "admin@test.ru", "password": "wrong"})
    res = client.post("/api/auth/login", json={"email": "admin@test.ru", "password": "Passw0rd1"})
    assert res.status_code == 429


def test_blocked_user_cannot_login(client, admin):
    client.put("/api/users/3", json={"is_active": False}, headers=admin)
    res = client.post("/api/auth/login", json={"email": "worker@test.ru", "password": "Passw0rd1"})
    assert res.status_code == 403


def test_blocked_user_token_stops_working(client, admin, worker):
    assert client.get("/api/auth/me", headers=worker).status_code == 200
    client.put("/api/users/3", json={"is_active": False}, headers=admin)
    assert client.get("/api/auth/me", headers=worker).status_code == 401


def test_requests_without_token_are_rejected(client):
    for url in ("/api/auth/me", "/api/orders", "/api/clients", "/api/stats/dashboard"):
        assert client.get(url).status_code == 401
    assert client.get("/api/orders", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_update_profile_and_password(client, worker):
    res = client.put("/api/auth/me", json={"full_name": "Иванов Иван", "phone": "+7 900 123-45-67"}, headers=worker)
    assert res.status_code == 200 and res.json["full_name"] == "Иванов Иван"

    bad = client.put("/api/auth/me", json={"current_password": "nope", "new_password": "NewPass123"}, headers=worker)
    assert bad.status_code == 422 and "current_password" in bad.json["error"]["details"]

    ok = client.put("/api/auth/me", json={"current_password": "Passw0rd1", "new_password": "NewPass123"}, headers=worker)
    assert ok.status_code == 200
    login = client.post("/api/auth/login", json={"email": "worker@test.ru", "password": "NewPass123"})
    assert login.status_code == 200
