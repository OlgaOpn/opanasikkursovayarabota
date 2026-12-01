"""Модульные тесты механизмов безопасности."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.errors import ApiError
from app.security import (LoginRateLimiter, create_token, decode_token, hash_password,
                          verify_password)


def test_password_hash_is_salted_and_verifiable():
    h1, h2 = hash_password("Secret123"), hash_password("Secret123")
    assert h1 != h2                       # разная соль
    assert h1.startswith("scrypt:")
    assert "Secret123" not in h1          # пароль не хранится в открытом виде
    assert verify_password(h1, "Secret123")
    assert not verify_password(h1, "secret123")


def test_token_roundtrip(app):
    with app.app_context():
        token = create_token(42, "manager")
        payload = decode_token(token)
    assert payload["sub"] == "42"
    assert payload["role"] == "manager"


def test_expired_token_rejected(app):
    with app.app_context():
        expired = jwt.encode(
            {"sub": "1", "role": "admin", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
            app.config["SECRET_KEY"], algorithm="HS256")
        with pytest.raises(ApiError) as exc:
            decode_token(expired)
    assert exc.value.code == "token_expired"


def test_token_with_wrong_signature_rejected(app):
    forged = jwt.encode({"sub": "1", "role": "admin"}, "another-secret-key-of-32-bytes!!!", algorithm="HS256")
    with app.app_context(), pytest.raises(ApiError) as exc:
        decode_token(forged)
    assert exc.value.status == 401


def test_rate_limiter_blocks_after_limit():
    limiter = LoginRateLimiter(limit=3, window=60)
    for _ in range(3):
        assert not limiter.is_blocked("1.2.3.4")
        limiter.register_failure("1.2.3.4")
    assert limiter.is_blocked("1.2.3.4")
    assert not limiter.is_blocked("5.6.7.8")
    limiter.reset("1.2.3.4")
    assert not limiter.is_blocked("1.2.3.4")


def test_rate_limiter_window_expires():
    limiter = LoginRateLimiter(limit=1, window=0)
    limiter.register_failure("ip")
    assert not limiter.is_blocked("ip")
