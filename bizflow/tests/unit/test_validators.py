"""Модульные тесты серверной валидации."""
import pytest

from app.errors import ValidationError
from app.validators import (EMAIL_RE, INN_RE, Field, escape_like, is_valid_date, parse_pagination,
                            validate, validate_password)

SCHEMA = {
    "name": Field(required=True, min_len=2, max_len=10),
    "age": Field(type=int, min_value=18, max_value=99),
    "kind": Field(choices=("a", "b"), default="a", nullable=False),
    "email": Field(pattern=EMAIL_RE, pattern_msg="bad email"),
    "flag": Field(type=bool),
}


def test_valid_data_is_cleaned_and_defaults_applied():
    data = validate({"name": "  Иван  ", "age": "30"}, SCHEMA)
    assert data == {"name": "Иван", "age": 30, "kind": "a"}


def test_required_field_missing():
    with pytest.raises(ValidationError) as exc:
        validate({}, SCHEMA)
    assert exc.value.details == {"name": "Обязательное поле"}


def test_partial_update_skips_missing_required():
    assert validate({"age": 20}, SCHEMA, partial=True) == {"age": 20}


def test_partial_update_rejects_explicit_empty_required():
    with pytest.raises(ValidationError) as exc:
        validate({"name": ""}, SCHEMA, partial=True)
    assert "name" in exc.value.details


@pytest.mark.parametrize("payload, field", [
    ({"name": "x"}, "name"),                       # слишком короткое
    ({"name": "x" * 11}, "name"),                  # слишком длинное
    ({"name": "Ok", "age": 10}, "age"),            # меньше минимума
    ({"name": "Ok", "age": "abc"}, "age"),         # не число
    ({"name": "Ok", "age": True}, "age"),          # bool не считается числом
    ({"name": "Ok", "kind": "z"}, "kind"),         # не из списка
    ({"name": "Ok", "email": "no-at"}, "email"),   # шаблон
    ({"name": "Ok", "flag": "yes"}, "flag"),       # не bool
    ({"name": 123}, "name"),                       # не строка
])
def test_invalid_values(payload, field):
    with pytest.raises(ValidationError) as exc:
        validate(payload, SCHEMA)
    assert field in exc.value.details


def test_non_dict_payload():
    with pytest.raises(ValidationError):
        validate(["not", "dict"], SCHEMA)


def test_not_nullable_field():
    with pytest.raises(ValidationError) as exc:
        validate({"name": "Ok", "kind": None}, SCHEMA)
    assert exc.value.details["kind"] == "Поле не может быть пустым"


@pytest.mark.parametrize("password, ok", [
    ("Passw0rd", True), ("короткий1", True), ("short1", False), ("onlyletters", False), ("12345678", False),
])
def test_password_policy(password, ok):
    assert (validate_password(password) is None) is ok


def test_inn_pattern():
    assert INN_RE.match("7701234567")
    assert INN_RE.match("770123456789")
    assert not INN_RE.match("77012345")
    assert not INN_RE.match("77012345ab")


def test_date_validation():
    assert is_valid_date("2026-12-10") is None
    assert is_valid_date("10.12.2026") is not None
    assert is_valid_date("2026-13-01") is not None


@pytest.mark.parametrize("args, expected", [
    ({}, (1, 10)), ({"page": "3", "page_size": "20"}, (3, 20)), ({"page": "-5"}, (1, 10)),
    ({"page_size": "1000"}, (1, 100)), ({"page": "abc", "page_size": "x"}, (1, 10)),
])
def test_pagination(args, expected):
    assert parse_pagination(args, 10, 100) == expected


def test_escape_like():
    assert escape_like("50%_off\\") == "50\\%\\_off\\\\"
