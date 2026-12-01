"""Применение миграций к БД: python -m scripts.migrate"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Config  # noqa: E402
from app.db import _connect, migrate  # noqa: E402

if __name__ == "__main__":
    conn = _connect(Config.DATABASE)
    applied = migrate(conn)
    print("Применены миграции: " + ", ".join(applied) if applied else "Схема БД актуальна.")
    conn.close()
