import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from jwt import InvalidTokenError

from app.core.config import get_settings
from app.core.errors import AppError

_password_hasher = PasswordHasher()


@dataclass(frozen=True)
class AccessTokenPayload:
    user_id: UUID
    role: str
    issued_at: datetime
    expires_at: datetime


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash without leaking errors."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def create_access_token(
    *,
    user_id: UUID,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Mint a short-lived signed JWT access token."""
    settings = get_settings()
    now = datetime.now(UTC)
    exp = now + (expires_delta or timedelta(minutes=settings.access_token_ttl_minutes))
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> AccessTokenPayload:
    """Validate and decode an access JWT; raises AppError(401) on any invalid/expired token."""
    settings = get_settings()
    try:
        raw = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "role", "type", "iat", "exp"]},
        )
    except InvalidTokenError as exc:
        raise AppError(
            code="unauthenticated",
            message="Authentication credentials are missing or invalid.",
            status_code=401,
        ) from exc

    if raw.get("type") != "access":
        raise AppError(
            code="unauthenticated",
            message="Authentication credentials are missing or invalid.",
            status_code=401,
        )

    try:
        user_id = UUID(str(raw["sub"]))
        role = str(raw["role"])
        issued_at = datetime.fromtimestamp(int(raw["iat"]), tz=UTC)
        expires_at = datetime.fromtimestamp(int(raw["exp"]), tz=UTC)
    except (ValueError, TypeError) as exc:
        raise AppError(
            code="unauthenticated",
            message="Authentication credentials are missing or invalid.",
            status_code=401,
        ) from exc

    return AccessTokenPayload(
        user_id=user_id,
        role=role,
        issued_at=issued_at,
        expires_at=expires_at,
    )


def generate_refresh_token() -> str:
    """Generate a high-entropy opaque refresh token suitable for HttpOnly cookie storage."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    """Return a deterministic SHA-256 hex digest for storing refresh tokens safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
