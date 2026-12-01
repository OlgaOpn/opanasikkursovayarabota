"""Наполнение БД демонстрационными данными.

Запуск:  python -m scripts.seed          (добавит данные, если БД пустая)
         python -m scripts.seed --reset  (удалит файл БД и создаст заново)
"""
import random
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from werkzeug.security import generate_password_hash  # noqa: E402

from app.config import Config  # noqa: E402
from app.db import _connect, migrate  # noqa: E402

DEMO_PASSWORD = {
    "admin@bizflow.local": "Admin123",
    "manager@bizflow.local": "Manager123",
    "ivanov@bizflow.local": "Employee123",
}

USERS = [
    ("admin@bizflow.local", "Соколова Анна Викторовна", "+7 (900) 100-00-01", "admin"),
    ("manager@bizflow.local", "Петров Дмитрий Сергеевич", "+7 (900) 100-00-02", "manager"),
    ("orlova@bizflow.local", "Орлова Мария Андреевна", "+7 (900) 100-00-03", "manager"),
    ("ivanov@bizflow.local", "Иванов Игорь Петрович", "+7 (900) 100-00-04", "employee"),
    ("smirnov@bizflow.local", "Смирнов Алексей Олегович", "+7 (900) 100-00-05", "employee"),
    ("kuznetsova@bizflow.local", "Кузнецова Елена Игоревна", "+7 (900) 100-00-06", "employee"),
    ("volkov@bizflow.local", "Волков Никита Романович", "+7 (900) 100-00-07", "employee"),
]

SERVICES = [
    ("Диагностика оргтехники", 800, "шт."),
    ("Заправка картриджа (ч/б)", 650, "шт."),
    ("Заправка картриджа (цветной)", 1200, "шт."),
    ("Ремонт принтера", 2500, "шт."),
    ("Ремонт ноутбука", 3500, "шт."),
    ("Установка ОС и драйверов", 1500, "шт."),
    ("Чистка системного блока", 900, "шт."),
    ("Настройка локальной сети", 4000, "час"),
    ("Выезд специалиста", 1000, "выезд"),
    ("Абонентское обслуживание (рабочее место)", 2200, "мес."),
    ("Восстановление данных", 5000, "шт."),
    ("Монтаж видеонаблюдения", 3000, "камера"),
]

COMPANIES = [
    "ООО «Альфа-Строй»", "ООО «Вектор»", "АО «Северная логистика»", "ООО «Медцентр Здоровье»",
    "ИП Ковалёв А.Н.", "ООО «Бухгалтерия Плюс»", "ООО «ТоргСнаб»", "ООО «Юридическое бюро Право»",
    "АО «ГорЭнерго»", "ООО «Кафе Уют»", "ООО «Стоматология Улыбка»", "ООО «Агентство Недвижимости Дом»",
    "ООО «Транспортная компания Путь»", "ООО «Школа английского Speak»", "ООО «Автосервис Мотор»",
    "ООО «Типография Оттиск»", "ООО «Фитнес-клуб Энергия»", "ООО «Аптека Здравица»",
]
PERSONS = [
    "Алексеев Павел Викторович", "Белова Ольга Николаевна", "Григорьев Сергей Иванович",
    "Денисова Татьяна Юрьевна", "Егоров Максим Андреевич", "Жукова Ирина Владимировна",
]

TITLES = [
    "Не печатает принтер в бухгалтерии", "Заправка картриджей для офиса", "Медленно работает ноутбук",
    "Настроить сеть в новом кабинете", "Профилактика рабочих мест", "Установить Windows и офисный пакет",
    "Восстановить удалённые файлы", "Монтаж камер на складе", "Шумит системный блок",
    "Подключить МФУ по сети", "Ежемесячное обслуживание офиса", "Замена термоплёнки в принтере",
    "Не включается ноутбук после залития", "Настройка Wi-Fi роутера", "Перенос рабочих мест в новый офис",
]


def make_inn(rnd: random.Random, length: int) -> str:
    return "".join(str(rnd.randint(0, 9)) for _ in range(length))


def seed(conn: sqlite3.Connection, rnd: random.Random | None = None) -> None:
    rnd = rnd or random.Random(42)
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        print("БД уже содержит данные — пропуск (используйте --reset).")
        return

    role_id = {r[1]: r[0] for r in conn.execute("SELECT id, code FROM roles")}
    for email, name, phone, role in USERS:
        pwd = DEMO_PASSWORD.get(email, "Employee123")
        conn.execute(
            "INSERT INTO users (email, password_hash, full_name, phone, role_id) VALUES (?, ?, ?, ?, ?)",
            (email, generate_password_hash(pwd, method="scrypt"), name, phone, role_id[role]),
        )
    users = {r["email"]: r["id"] for r in conn.execute("SELECT id, email FROM users")}
    managers = [users["manager@bizflow.local"], users["orlova@bizflow.local"]]
    employees = [users[e] for e, *_, role in USERS if role == "employee"]

    for name, price, unit in SERVICES:
        conn.execute("INSERT INTO services (name, price, unit) VALUES (?, ?, ?)", (name, price, unit))
    services = [(r["id"], r["price"]) for r in conn.execute("SELECT id, price FROM services")]

    # Время в БД хранится в UTC (как и datetime('now') в SQLite)
    now = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
    for i, name in enumerate(COMPANIES):
        conn.execute(
            "INSERT INTO clients (name, client_type, inn, phone, email, address, created_by, created_at) "
            "VALUES (?, 'company', ?, ?, ?, ?, ?, ?)",
            (name, make_inn(rnd, 10), f"+7 (495) {200 + i:03d}-{rnd.randint(10, 99)}-{rnd.randint(10, 99)}",
             f"office{i + 1}@example.ru", f"г. Москва, ул. Примерная, д. {i + 3}",
             rnd.choice(managers), (now - timedelta(days=60 - i)).isoformat(" ")),
        )
    for i, name in enumerate(PERSONS):
        conn.execute(
            "INSERT INTO clients (name, client_type, inn, phone, email, created_by, created_at) "
            "VALUES (?, 'person', ?, ?, ?, ?, ?)",
            (name, make_inn(rnd, 12), f"+7 (916) {300 + i:03d}-{rnd.randint(10, 99)}-{rnd.randint(10, 99)}",
             f"client{i + 1}@mail.example", rnd.choice(managers), (now - timedelta(days=50 - i)).isoformat(" ")),
        )
    clients = [r[0] for r in conn.execute("SELECT id FROM clients")]

    status_flow = {
        "new": [], "in_progress": ["in_progress"], "waiting": ["in_progress", "waiting"],
        "done": ["in_progress", "done"], "cancelled": ["cancelled"],
    }
    for n in range(1, 61):
        created = now - timedelta(days=rnd.randint(0, 29), hours=rnd.randint(0, 9), minutes=rnd.randint(0, 59))
        status = rnd.choices(list(status_flow), weights=[15, 25, 10, 40, 10])[0]
        assignee = rnd.choice(employees) if status != "new" or rnd.random() < 0.5 else None
        due = (created + timedelta(days=rnd.randint(2, 14))).date().isoformat()
        manager = rnd.choice(managers)
        cur = conn.execute(
            "INSERT INTO orders (number, client_id, assignee_id, title, description, status, priority, "
            "due_date, created_by, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (f"BF-{created.year}-{n:05d}", rnd.choice(clients), assignee, rnd.choice(TITLES),
             "Заявка создана по телефонному обращению клиента.", status,
             rnd.choices(["low", "normal", "high", "urgent"], weights=[15, 50, 25, 10])[0],
             due, manager, created.isoformat(" "),
             min(created + timedelta(days=rnd.randint(0, 3)), now).isoformat(" ")),
        )
        oid = cur.lastrowid
        for sid, price in rnd.sample(services, rnd.randint(1, 3)):
            conn.execute("INSERT INTO order_items (order_id, service_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                         (oid, sid, rnd.randint(1, 4), price))
        conn.execute("INSERT INTO order_history (order_id, user_id, action, new_status, created_at) "
                     "VALUES (?, ?, 'created', 'new', ?)", (oid, manager, created.isoformat(" ")))
        prev, t = "new", created
        for st in status_flow[status]:
            t = min(t + timedelta(hours=rnd.randint(1, 30)), now)
            conn.execute(
                "INSERT INTO order_history (order_id, user_id, action, old_status, new_status, created_at) "
                "VALUES (?, ?, 'status_changed', ?, ?, ?)", (oid, assignee or manager, prev, st, t.isoformat(" ")))
            prev = st
    conn.commit()
    print(f"Демо-данные созданы: {len(USERS)} пользователей, {len(clients)} клиентов, "
          f"{len(SERVICES)} услуг, 60 заявок.")


def main() -> None:
    path = Path(Config.DATABASE)
    if "--reset" in sys.argv and path.exists():
        path.unlink()
        for suffix in ("-wal", "-shm"):
            Path(str(path) + suffix).unlink(missing_ok=True)
    conn = _connect(str(path))
    applied = migrate(conn)
    if applied:
        print("Применены миграции:", ", ".join(applied))
    seed(conn)
    conn.close()


if __name__ == "__main__":
    main()
