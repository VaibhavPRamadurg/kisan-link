from typing import Literal, cast

from fastapi import APIRouter, Cookie, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.domains.auth.dependencies import get_capabilities_for_role, get_current_user
from app.domains.auth.models import User
from app.domains.auth.schemas import (
    AuthResponse,
    LoginRequest,
    PermissionsResponse,
    RegisterRequest,
    UserSummary,
)
from app.domains.auth.service import (
    build_user_summary,
    login_user,
    logout_user_session,
    refresh_user_session,
    register_user,
)

REFRESH_COOKIE_NAME = "kisan_refresh_token"
REFRESH_COOKIE_PATH = "/api/v1/auth"

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
        max_age=settings.refresh_token_ttl_days * 24 * 60 * 60,
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new farmer or consumer account",
)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> AuthResponse:
    auth_response, raw_refresh = register_user(db, payload)
    _set_refresh_cookie(response, raw_refresh)
    return auth_response


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Sign in with email and password",
)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> AuthResponse:
    auth_response, raw_refresh = login_user(db, payload)
    _set_refresh_cookie(response, raw_refresh)
    return auth_response


@router.post(
    "/refresh",
    response_model=AuthResponse,
    summary="Rotate the HttpOnly refresh cookie and mint a fresh access token",
)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),  # noqa: B008
) -> AuthResponse:
    auth_response, new_raw_refresh = refresh_user_session(db, refresh_token)
    _set_refresh_cookie(response, new_raw_refresh)
    return auth_response


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke the active refresh session and clear the refresh cookie",
)
def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),  # noqa: B008
) -> Response:
    logout_user_session(db, refresh_token)
    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get(
    "/me",
    response_model=UserSummary,
    summary="Return the currently authenticated user summary",
)
def me(
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> UserSummary:
    return build_user_summary(db, current_user)


@router.get(
    "/permissions",
    response_model=PermissionsResponse,
    summary="Return the authenticated user's role and server-enforced capabilities",
)
def permissions(
    current_user: User = Depends(get_current_user),  # noqa: B008
) -> PermissionsResponse:
    role = cast(Literal["farmer", "consumer", "admin"], current_user.role)
    return PermissionsResponse(
        role=role,
        capabilities=get_capabilities_for_role(current_user.role),
    )
