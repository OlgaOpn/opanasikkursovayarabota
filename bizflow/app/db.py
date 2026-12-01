"""Работа с БД SQLite: подключение, миграции, вспомогательные функции."""
import sqlite3
from pathlib import Path

from flask import current_app, g

from .config import BASE_DIR

MIGRATIONS_DIR = BASE_DIR / "migrations"

# Для тестов с ":memory:" держим одно общее соединение на приложение
_shared_memory_connections: dict[int, sqlite3.Connection] = {}


def _connect(path: str) -> sqlite3.Connection:
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    return conn


def get_db() -> sqlite3.Connection:
    """Соединение с БД в рамках текущего запроса."""
    if "db" not in g:
        path = current_app.config["DATABASE"]
        if path == ":memory:":
            key = id(current_app._get_current_object())
            if key not in _shared_memory_connections:
                _shared_memory_connections[key] = _connect(path)
            g.db = _shared_memory_connections[key]
            g.db_shared = True
        else:
            g.db = _connect(path)
            g.db_shared = False
    return g.db


def close_db(_exc=None) -> None:
    db = g.pop("db", None)
    shared = g.pop("db_shared", False)
    if db is not None and not shared:
        db.close()


def migrate(conn: sqlite3.Connection) -> list[str]:
    """Применяет непримененные SQL-миграции по порядку. Возвращает список применённых."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        " version TEXT PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT (datetime('now')))"
    )
    applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
    done = []
    for file in sorted(MIGRATIONS_DIR.glob("*.sql")):
        version = file.stem
        if version in applied:
            continue
        conn.executescript(file.read_text(encoding="utf-8"))
        conn.execute("INSERT INTO schema_migrations (version) VALUES (?)", (version,))
        conn.commit()
        done.append(version)
    return done


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
    with app.app_context():
        migrate(get_db())


def row_to_dict(row) -> dict | None:
    return dict(row) if row is not None else None


def rows_to_list(rows) -> list[dict]:
    return [dict(r) for r in rows]
