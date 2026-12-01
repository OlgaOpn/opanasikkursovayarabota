"""Общие функции для API-модулей."""
import math

from flask import current_app, request

from ..validators import parse_pagination


def get_pagination() -> tuple[int, int]:
    return parse_pagination(
        request.args,
        current_app.config["PAGE_SIZE_DEFAULT"],
        current_app.config["PAGE_SIZE_MAX"],
    )


def paginated(items: list, total: int, page: int, size: int) -> dict:
    return {
        "items": items,
        "page": page,
        "page_size": size,
        "total": total,
        "pages": math.ceil(total / size) if size else 0,
    }


def json_body() -> dict:
    return request.get_json(silent=True)


def sort_clause(allowed: dict[str, str], default: str) -> str:
    """Безопасно формирует ORDER BY только из белого списка столбцов.

    Параметр ?sort=field или ?sort=-field (по убыванию).
    """
    raw = request.args.get("sort", default)
    desc = raw.startswith("-")
    key = raw.lstrip("-")
    column = allowed.get(key)
    if column is None:
        desc = default.startswith("-")
        column = allowed[default.lstrip("-")]
    return f"{column} {'DESC' if desc else 'ASC'}"
