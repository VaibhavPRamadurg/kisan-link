"""Authenticated owner-scoped Notifications Inbox & Preferences routes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.auth.dependencies import get_current_user
from app.domains.auth.models import User
from app.domains.notifications.schemas import (
    NotificationListResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdateRequest,
    NotificationResponse,
)
from app.domains.notifications.service import (
    get_user_preference_response,
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    update_user_preference,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListResponse, summary="List own in-app notifications")
def list_notifications_route(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> NotificationListResponse:
    return list_user_notifications(
        db,
        user_id=current_user.id,
        unread_only=unread_only,
        limit=limit,
        cursor=cursor,
    )


@router.post(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark one notification as read (owner only)",
)
def mark_notification_read_route(
    notification_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NotificationResponse:
    return mark_notification_read(db, user_id=current_user.id, notification_id=notification_id)


@router.post(
    "/read-all",
    response_model=dict[str, int],
    summary="Mark all own notifications as read",
)
def mark_all_read_route(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, int]:
    updated = mark_all_notifications_read(db, user_id=current_user.id)
    return {"marked_read": updated}


@router.get(
    "/preferences",
    response_model=NotificationPreferenceResponse,
    summary="Get own notification preferences",
)
def get_preferences_route(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NotificationPreferenceResponse:
    return get_user_preference_response(db, user_id=current_user.id)


@router.patch(
    "/preferences",
    response_model=NotificationPreferenceResponse,
    summary="Update own notification preferences",
)
def update_preferences_route(
    payload: NotificationPreferenceUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NotificationPreferenceResponse:
    return update_user_preference(db, user_id=current_user.id, payload=payload)
