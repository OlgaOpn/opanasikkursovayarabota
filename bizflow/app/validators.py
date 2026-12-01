"""Серверная валидация входных данных (без внешних библиотек).

Схема — словарь {поле: Field(...)}. Функция validate() возвращает очищенные данные
или выбрасывает ValidationError со словарём ошибок по полям.
"""
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable

from .errors import ValidationError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?[0-9\s\-()]{7,20}$")
INN_RE = re.compile(r"^(\d{10}|\d{12})$")


@dataclass
class Field:
    type: type = str
    required: bool = False
    min_len: int | None = None
    max_len: int | None = None
    min_value: float | None = None
    max_value: float | None = None
    choices: tuple | None = None
    pattern: re.Pattern | None = None
    pattern_msg: str = "Неверный формат"
    nullable: bool = True
    custom: Callable[[Any], str | None] | None = None
    default: Any = field(default=None)


def is_valid_date(value: str) -> str | None:
    try:
        date.fromisoformat(value)
        return None
    except (TypeError, ValueError):
        return "Дата должна быть в формате ГГГГ-ММ-ДД"


def validate(data: dict | None, schema: dict[str, Field], partial: bool = False) -> dict:
    """Проверяет данные по схеме. partial=True — для PATCH/PUT частичного обновления."""
    if not isinstance(data, dict):
        raise ValidationError({"_": "Ожидается JSON-объект"})
    errors: dict[str, str] = {}
    clean: dict[str, Any] = {}

    for name, rule in schema.items():
        present = name in data
        value = data.get(name)

        if isinstance(value, str):
            value = value.strip()
            if value == "":
                value = None

        if value is None:
            if rule.required and (not partial or present):
                errors[name] = "Обязательное поле"
            elif present:
                if not rule.nullable:
                    errors[name] = "Поле не может быть пустым"
                else:
                    clean[name] = None
            elif not partial and rule.default is not None:
                clean[name] = rule.default
            continue

        # Приведение типов
        try:
            if rule.type is int:
                if isinstance(value, bool):
                    raise ValueError
                value = int(value)
            elif rule.type is float:
                if isinstance(value, bool):
                    raise ValueError
                value = float(value)
            elif rule.type is bool:
                if not isinstance(value, bool):
                    raise ValueError
            elif rule.type is str:
                if not isinstance(value, str):
                    raise ValueError
            elif rule.type is list:
                if not isinstance(value, list):
                    raise ValueError
        except (TypeError, ValueError):
            errors[name] = "Неверный тип значения"
            continue

        if isinstance(value, str):
            if rule.min_len is not None and len(value) < rule.min_len:
                errors[name] = f"Минимальная длина — {rule.min_len} символов"
                continue
            if rule.max_len is not None and len(value) > rule.max_len:
                errors[name] = f"Максимальная длина — {rule.max_len} символов"
                continue
            if rule.pattern is not None and not rule.pattern.match(value):
                errors[name] = rule.pattern_msg
                continue
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if rule.min_value is not None and value < rule.min_value:
                errors[name] = f"Значение должно быть не меньше {rule.min_value}"
                continue
            if rule.max_value is not None and value > rule.max_value:
                errors[name] = f"Значение должно быть не больше {rule.max_value}"
                continue
        if rule.choices is not None and value not in rule.choices:
            errors[name] = "Недопустимое значение. Допустимо: " + ", ".join(map(str, rule.choices))
            continue
        if rule.custom is not None:
            msg = rule.custom(value)
            if msg:
                errors[name] = msg
                continue
        clean[name] = value

    if errors:
        raise ValidationError(errors)
    return clean


def validate_password(value: str) -> str | None:
    if len(value) < 8:
        return "Пароль должен содержать не менее 8 символов"
    if not re.search(r"[A-Za-zА-Яа-я]", value) or not re.search(r"\d", value):
        return "Пароль должен содержать буквы и цифры"
    return None


def parse_pagination(args, default_size: int, max_size: int) -> tuple[int, int]:
    try:
        page = max(1, int(args.get("page", 1)))
    except ValueError:
        page = 1
    try:
        size = int(args.get("page_size", default_size))
    except ValueError:
        size = default_size
    size = min(max(1, size), max_size)
    return page, size


def escape_like(term: str) -> str:
    """Экранирует спецсимволы LIKE, чтобы поиск по '%' или '_' работал буквально."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
