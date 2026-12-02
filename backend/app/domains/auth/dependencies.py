from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.domains.auth.models import User

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> User:
    """Resolve and validate the authenticated active user from a Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(
            code="unauthenticated",
            message="Authentication credentials are missing or invalid.",
            status_code=401,
        )

    payload = decode_access_token(credentials.credentials)
    user = db.scalar(select(User).where(User.id == payload.user_id))
    if user is None or not user.is_active:
        raise AppError(
            code="unauthenticated",
            message="Authentication credentials are missing or invalid.",
            status_code=401,
        )
    return user
