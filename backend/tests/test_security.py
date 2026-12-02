from datetime import timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def test_password_hash_and_verify_round_trip() -> None:
    raw = "S3cure-Farmer-Pass!"
    digest = hash_password(raw)

    assert digest != raw
    assert digest.startswith("$argon2")
    assert verify_password(raw, digest) is True
    assert verify_password("wrong-password", digest) is False
    assert verify_password(raw, "not-a-valid-hash") is False


def test_access_token_round_trip() -> None:
    user_id = uuid4()
    token = create_access_token(user_id=user_id, role="farmer")
    decoded = decode_access_token(token)

    assert decoded.user_id == user_id
    assert decoded.role == "farmer"
    assert decoded.expires_at > decoded.issued_at


def test_expired_access_token_raises_unauthenticated() -> None:
    token = create_access_token(
        user_id=uuid4(),
        role="consumer",
        expires_delta=timedelta(seconds=-5),
    )

    with pytest.raises(AppError) as exc_info:
        decode_access_token(token)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "unauthenticated"


def test_tampered_or_wrong_type_token_rejected() -> None:
    settings = get_settings()
    wrong_type = jwt.encode(
        {
            "sub": str(uuid4()),
            "role": "admin",
            "type": "refresh",
            "iat": 1_700_000_000,
            "exp": 4_102_444_800,
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(AppError) as exc_info:
        decode_access_token(wrong_type)
    assert exc_info.value.status_code == 401

    with pytest.raises(AppError) as bad_sig:
        decode_access_token("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.invalid")
    assert bad_sig.value.status_code == 401


def test_refresh_token_generation_and_hashing() -> None:
    t1 = generate_refresh_token()
    t2 = generate_refresh_token()

    assert t1 != t2
    assert len(t1) >= 48
    h1 = hash_refresh_token(t1)
    assert len(h1) == 64
    assert h1 == hash_refresh_token(t1)
    assert h1 != hash_refresh_token(t2)


def test_production_settings_reject_placeholder_secret_and_insecure_cookie() -> None:
    with pytest.raises(ValidationError):
        Settings(app_env="production")

    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            jwt_secret_key="x" * 40,
            cookie_secure=False,
        )

    valid_prod = Settings(
        app_env="production",
        jwt_secret_key="x" * 40,
        cookie_secure=True,
    )
    assert valid_prod.app_env == "production"
