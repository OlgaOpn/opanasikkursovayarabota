-- 001_init.sql — начальная схема БД «BizFlow»
-- Нормализация: 3НФ. Справочники вынесены в отдельные таблицы,
-- позиции заказа — в order_items, история изменений — в order_history.

PRAGMA foreign_keys = ON;

CREATE TABLE roles (
    id          INTEGER PRIMARY KEY,
    code        TEXT    NOT NULL UNIQUE CHECK (code IN ('admin', 'manager', 'employee')),
    name        TEXT    NOT NULL
);

CREATE TABLE users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    email           TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash   TEXT    NOT NULL,
    full_name       TEXT    NOT NULL CHECK (length(full_name) BETWEEN 2 AND 120),
    phone           TEXT,
    role_id         INTEGER NOT NULL REFERENCES roles(id) ON UPDATE CASCADE,
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE clients (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL CHECK (length(name) BETWEEN 2 AND 200),
    client_type TEXT    NOT NULL DEFAULT 'company' CHECK (client_type IN ('company', 'person')),
    inn         TEXT    UNIQUE CHECK (inn IS NULL OR length(inn) IN (10, 12)),
    phone       TEXT,
    email       TEXT,
    address     TEXT,
    note        TEXT,
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE services (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    price       REAL    NOT NULL CHECK (price >= 0),
    unit        TEXT    NOT NULL DEFAULT 'шт.',
    is_active   INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE orders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    number      TEXT    NOT NULL UNIQUE,
    client_id   INTEGER NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
    assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    title       TEXT    NOT NULL CHECK (length(title) BETWEEN 3 AND 200),
    description TEXT,
    status      TEXT    NOT NULL DEFAULT 'new'
                CHECK (status IN ('new', 'in_progress', 'waiting', 'done', 'cancelled')),
    priority    TEXT    NOT NULL DEFAULT 'normal'
                CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
    due_date    TEXT,
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE order_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id    INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    service_id  INTEGER NOT NULL REFERENCES services(id) ON DELETE RESTRICT,
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    unit_price  REAL    NOT NULL CHECK (unit_price >= 0),
    UNIQUE (order_id, service_id)
);

CREATE TABLE order_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id    INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action      TEXT    NOT NULL,
    old_status  TEXT,
    new_status  TEXT,
    comment     TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

INSERT INTO roles (id, code, name) VALUES
    (1, 'admin',    'Администратор'),
    (2, 'manager',  'Менеджер'),
    (3, 'employee', 'Сотрудник (исполнитель)');
