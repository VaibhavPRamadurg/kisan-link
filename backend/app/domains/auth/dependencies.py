from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.domains.auth.models import User, UserRole

_bearer_scheme = HTTPBearer(auto_error=False)

ROLE_CAPABILITIES: dict[UserRole, tuple[str, ...]] = {
    UserRole.FARMER: (
        "profile:read_own",
        "profile:write_own",
        "listings:write_own",
        "listings:browse",
        "prices:read",
        "crop_id:submit",
        "orders:read_own_sales",
        "analytics:read_own",
    ),
    UserRole.CONSUMER: (
        "profile:read_own",
        "profile:write_own",
        "listings:browse",
        "prices:read",
        "orders:place_simulated",
        "orders:read_own_purchases",
        "analytics:read_own",
    ),
    UserRole.ADMIN: (
        "profile:read_own",
        "profile:write_own",
        "profile:override_audited",
        "listings:browse",
        "listings:moderate_audited",
        "prices:read",
        "prices:ingest_audited",
        "orders:read_all",
        "logistics:assign_batch_audited",
        "analytics:read_aggregate",
    ),
}


def get_capabilities_for_role(role: str) -> list[str]:
    """Return the server-defined capabilities for a role per docs/role-matrix.md."""
    try:
        role_enum = UserRole(role)
    except ValueError:
        return []
    return list(ROLE_CAPABILITIES[role_enum])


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


def require_roles(*allowed_roles: UserRole) -> Callable[..., User]:
    """Server-side RBAC dependency factory. Enforces docs/role-matrix.md."""
    allowed = frozenset(role.value for role in allowed_roles)

    def _check_role(current_user: User = Depends(get_current_user)) -> User:  # noqa: B008
        if current_user.role not in allowed:
            raise AppError(
                code="forbidden",
                message="You do not have permission to perform this action.",
                status_code=403,
            )
        return current_user

    return _check_role
