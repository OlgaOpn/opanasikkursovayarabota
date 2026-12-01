"""Конфигурация приложения. Значения берутся из переменных окружения."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Простейшая загрузка .env без внешних зависимостей."""
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me-please-32bytes")
    DATABASE = os.environ.get("DATABASE", str(BASE_DIR / "instance" / "bizflow.sqlite3"))
    JWT_TTL_MINUTES = int(os.environ.get("JWT_TTL_MINUTES", "480"))
    PAGE_SIZE_DEFAULT = 10
    PAGE_SIZE_MAX = 100
    TESTING = False


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key-for-pytest-only-32b"
    DATABASE = ":memory:"
