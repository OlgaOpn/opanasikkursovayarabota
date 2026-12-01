"""Общие фикстуры pytest: приложение с временной БД и авторизованные клиенты разных ролей."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.config import TestConfig  # noqa: E402
from app.db import get_db  # noqa: E402
from app.security import hash_password, login_limiter  # noqa: E402

PASSWORD = "Passw0rd1"


@pytest.fixture()
def app(tmp_path):
    class Cfg(TestConfig):
        DATABASE = str(tmp_path / "test.sqlite3")

    application = create_app(Cfg)
    login_limiter._attempts.clear()
    with application.app_context():
        db = get_db()
        pwd = hash_password(PASSWORD)
        db.executemany(
            "INSERT INTO users (email, password_hash, full_name, role_id) VALUES (?, ?, ?, ?)",
            [
                ("admin@test.ru", pwd, "Админ Тестовый", 1),
                ("manager@test.ru", pwd, "Менеджер Тестовый", 2),
                ("worker@test.ru", pwd, "Сотрудник Первый", 3),
                ("worker2@test.ru", pwd, "Сотрудник Второй", 3),
            ],
        )
        db.executemany(
            "INSERT INTO services (name, price, unit) VALUES (?, ?, ?)",
            [("Диагностика", 800, "шт."), ("Ремонт", 2500, "шт."), ("Выезд", 1000, "выезд")],
        )
        db.execute("INSERT INTO clients (name, inn, phone) VALUES ('ООО «Ромашка»', '7701234567', '+7 495 111-22-33')")
        db.commit()
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def _login(client, email):
    res = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert res.status_code == 200, res.json
    return {"Authorization": f"Bearer {res.json['token']}"}


@pytest.fixture()
def admin(client):
    return _login(client, "admin@test.ru")


@pytest.fixture()
def manager(client):
    return _login(client, "manager@test.ru")


@pytest.fixture()
def worker(client):
    return _login(client, "worker@test.ru")


@pytest.fixture()
def worker2(client):
    return _login(client, "worker2@test.ru")


@pytest.fixture()
def make_order(client, manager):
    """Фабрика заявок: создаёт заявку от имени менеджера."""

    def _make(**overrides):
        body = {"client_id": 1, "title": "Не работает принтер", "assignee_id": 3,
                "items": [{"service_id": 1, "quantity": 1}, {"service_id": 2, "quantity": 2}]}
        body.update(overrides)
        res = client.post("/api/orders", json=body, headers=manager)
        assert res.status_code == 201, res.json
        return res.json

    return _make
