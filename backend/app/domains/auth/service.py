from datetime import UTC, datetime, timedelta
from typing import Literal, cast

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.domains.auth.models import RefreshSession, User
from app.domains.auth.schemas import AuthResponse, LoginRequest, RegisterRequest, UserSummary
from app.domains.users.models import Profile

INVALID_CREDENTIALS_MSG = "Invalid email or password."
UNAUTHENTICATED_MSG = "Authentication credentials are missing or invalid."


def _to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def build_user_summary(db: Session, user: User) -> UserSummary:
    profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
    full_name = profile.full_name if profile is not None else ""
    role = cast(Literal["farmer", "consumer", "admin"], user.role)
    return UserSummary(
        id=user.id,
        email=user.email,
        role=role,
        is_active=user.is_active,
        full_name=full_name,
        created_at=_to_utc(user.created_at),
    )


def _issue_session_tokens(db: Session, user: User) -> tuple[AuthResponse, str]:
    settings = get_settings()
    raw_refresh = generate_refresh_token()
    now = datetime.now(UTC)
    session = RefreshSession(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=now + timedelta(days=settings.refresh_token_ttl_days),
    )
    db.add(session)

    access_token = create_access_token(user_id=user.id, role=user.role)
    response = AuthResponse(
        access_token=access_token,
        expires_in=settings.access_token_ttl_minutes * 60,
        user=build_user_summary(db, user),
    )
    return response, raw_refresh


def register_user(db: Session, payload: RegisterRequest) -> tuple[AuthResponse, str]:
    """Register a farmer or consumer account with an initial profile and refresh session."""
    existing = db.scalar(select(User.id).where(User.email == payload.email))
    if existing is not None:
        raise AppError(
            code="conflict",
            message="An account with this email already exists.",
            status_code=409,
        )

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = Profile(user_id=user.id, full_name=payload.full_name)
    db.add(profile)
    db.flush()

    response, raw_refresh = _issue_session_tokens(db, user)
    db.commit()
    return response, raw_refresh


def login_user(db: Session, payload: LoginRequest) -> tuple[AuthResponse, str]:
    """Authenticate an existing active user with generic failure messages."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError(
            code="unauthenticated",
            message=INVALID_CREDENTIALS_MSG,
            status_code=401,
        )

    if not user.is_active:
        raise AppError(
            code="forbidden",
            message="This account is inactive.",
            status_code=403,
        )

    response, raw_refresh = _issue_session_tokens(db, user)
    db.commit()
    return response, raw_refresh


def refresh_user_session(db: Session, raw_refresh_token: str | None) -> tuple[AuthResponse, str]:
    """Rotate a valid refresh token. Revoked-token reuse revokes all active sessions for safety."""
    if not raw_refresh_token:
        raise AppError(code="unauthenticated", message=UNAUTHENTICATED_MSG, status_code=401)

    token_hash = hash_refresh_token(raw_refresh_token)
    session = db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_hash))
    if session is None:
        raise AppError(code="unauthenticated", message=UNAUTHENTICATED_MSG, status_code=401)

    now = datetime.now(UTC)
    if session.revoked_at is not None:
        # Possible token replay: revoke all active sessions for this user.
        db.execute(
            update(RefreshSession)
            .where(
                RefreshSession.user_id == session.user_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        db.commit()
        raise AppError(code="unauthenticated", message=UNAUTHENTICATED_MSG, status_code=401)

    if _to_utc(session.expires_at) <= now:
        session.revoked_at = now
        db.commit()
        raise AppError(code="unauthenticated", message=UNAUTHENTICATED_MSG, status_code=401)

    user = db.scalar(select(User).where(User.id == session.user_id))
    if user is None or not user.is_active:
        session.revoked_at = now
        db.commit()
        raise AppError(code="unauthenticated", message=UNAUTHENTICATED_MSG, status_code=401)

    session.revoked_at = now
    response, new_raw_refresh = _issue_session_tokens(db, user)
    db.commit()
    return response, new_raw_refresh


def logout_user_session(db: Session, raw_refresh_token: str | None) -> None:
    """Revoke the provided refresh session if it exists. Always idempotent."""
    if not raw_refresh_token:
        return

    token_hash = hash_refresh_token(raw_refresh_token)
    session = db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_hash))
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.now(UTC)
        db.commit()
