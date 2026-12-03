"""Notification preference enforcement and multi-channel dispatch service."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.pagination import decode_timestamp_cursor, encode_timestamp_cursor
from app.domains.notifications.models import (
    Notification,
    NotificationChannel,
    NotificationDeliveryAttempt,
    NotificationDeliveryStatus,
    NotificationPreference,
)
from app.domains.notifications.providers import (
    NotificationChannelProvider,
    get_default_channel_providers,
)
from app.domains.notifications.schemas import (
    NotificationListResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdateRequest,
    NotificationResponse,
)
from app.domains.notifications.templates import render_notification_template


def get_or_create_preference(db: Session, user_id: UUID) -> NotificationPreference:
    pref = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user_id)
    )
    if pref is None:
        pref = NotificationPreference(
            user_id=user_id,
            in_app_enabled=True,
            email_enabled=False,
            sms_enabled=False,
            muted_event_types=[],
        )
        db.add(pref)
        db.flush()
    return pref


def _channel_enabled(pref: NotificationPreference, channel: NotificationChannel) -> bool:
    if channel == NotificationChannel.IN_APP:
        return pref.in_app_enabled
    if channel == NotificationChannel.EMAIL:
        return pref.email_enabled
    if channel == NotificationChannel.SMS:
        return pref.sms_enabled
    return False


def dispatch_notification(
    db: Session,
    *,
    user_id: UUID,
    event_type: str,
    context: dict[str, Any],
    requested_channels: tuple[NotificationChannel, ...] = (NotificationChannel.IN_APP,),
    providers: dict[NotificationChannel, NotificationChannelProvider] | None = None,
    commit: bool = True,
) -> tuple[Notification | None, list[NotificationDeliveryAttempt]]:
    """Render and dispatch a notification while strictly respecting user preferences.

    - If `event_type` is muted or all in-app channels are disabled, no inbox item is shown
      when in-app is skipped; if a notification record is created, every requested channel
      logs an explicit `NotificationDeliveryAttempt`.
    - External channels (email/SMS) never claim delivery when unconfigured; they log
      `provider_disabled`.
    """
    pref = get_or_create_preference(db, user_id)
    title, body = render_notification_template(event_type, context)
    resolved_providers = providers or get_default_channel_providers()

    is_muted = event_type in set(pref.muted_event_types)
    in_app_allowed = (
        not is_muted and NotificationChannel.IN_APP in requested_channels and pref.in_app_enabled
    )

    if not in_app_allowed and requested_channels == (NotificationChannel.IN_APP,):
        # Respect user mute / in-app opt-out cleanly without polluting inbox.
        return None, []

    notification = Notification(
        user_id=user_id,
        event_type=event_type,
        title=title,
        body=body,
        metadata_json=dict(context),
        is_read=False,
    )
    db.add(notification)
    db.flush()

    attempts: list[NotificationDeliveryAttempt] = []
    for channel in requested_channels:
        if is_muted or not _channel_enabled(pref, channel):
            attempt = NotificationDeliveryAttempt(
                notification_id=notification.id,
                channel=channel.value,
                provider_name="preference_guard",
                status=NotificationDeliveryStatus.SKIPPED_BY_PREFERENCE.value,
                detail_message=(f"Skipped '{event_type}' on {channel.value} per user preferences."),
            )
        else:
            provider = resolved_providers.get(channel)
            if provider is None:
                attempt = NotificationDeliveryAttempt(
                    notification_id=notification.id,
                    channel=channel.value,
                    provider_name="unconfigured",
                    status=NotificationDeliveryStatus.PROVIDER_DISABLED.value,
                    detail_message=f"No provider configured for {channel.value}.",
                )
            else:
                result = provider.send(user_id=user_id, title=title, body=body)
                attempt = NotificationDeliveryAttempt(
                    notification_id=notification.id,
                    channel=result.channel.value,
                    provider_name=result.provider_name,
                    status=result.status.value,
                    detail_message=result.detail_message,
                )
        db.add(attempt)
        attempts.append(attempt)

    if commit:
        db.commit()
        db.refresh(notification)
    else:
        db.flush()
    return notification, attempts


def _serialize_notification(n: Notification) -> NotificationResponse:
    return NotificationResponse(
        id=n.id,
        event_type=n.event_type,
        title=n.title,
        body=n.body,
        metadata_json=dict(n.metadata_json),
        is_read=n.is_read,
        read_at=n.read_at,
        created_at=n.created_at,
    )


def list_user_notifications(
    db: Session,
    *,
    user_id: UUID,
    unread_only: bool = False,
    limit: int = 20,
    cursor: str | None = None,
) -> NotificationListResponse:
    unread_count = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )

    stmt = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    if cursor is not None:
        cursor_created_at, cursor_id = decode_timestamp_cursor(cursor)
        stmt = stmt.where(
            or_(
                Notification.created_at < cursor_created_at,
                and_(
                    Notification.created_at == cursor_created_at,
                    Notification.id < cursor_id,
                ),
            )
        )

    stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit + 1)
    rows = list(db.scalars(stmt).all())
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    next_cursor = (
        encode_timestamp_cursor(created_at=page_rows[-1].created_at, item_id=page_rows[-1].id)
        if has_more and page_rows
        else None
    )
    return NotificationListResponse(
        items=[_serialize_notification(n) for n in page_rows],
        unread_count=unread_count,
        next_cursor=next_cursor,
    )


def mark_notification_read(
    db: Session,
    *,
    user_id: UUID,
    notification_id: UUID,
) -> NotificationResponse:
    notif = db.get(Notification, notification_id)
    if notif is None or notif.user_id != user_id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Notification not found.")
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(UTC)
        db.commit()
        db.refresh(notif)
    return _serialize_notification(notif)


def mark_all_notifications_read(db: Session, *, user_id: UUID) -> int:
    now = datetime.now(UTC)
    unread = list(
        db.scalars(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        ).all()
    )
    for item in unread:
        item.is_read = True
        item.read_at = now
    db.commit()
    return len(unread)


def get_user_preference_response(db: Session, *, user_id: UUID) -> NotificationPreferenceResponse:
    pref = get_or_create_preference(db, user_id)
    db.commit()
    return NotificationPreferenceResponse(
        in_app_enabled=pref.in_app_enabled,
        email_enabled=pref.email_enabled,
        sms_enabled=pref.sms_enabled,
        muted_event_types=list(pref.muted_event_types),
    )


def update_user_preference(
    db: Session,
    *,
    user_id: UUID,
    payload: NotificationPreferenceUpdateRequest,
) -> NotificationPreferenceResponse:
    pref = get_or_create_preference(db, user_id)
    if payload.in_app_enabled is not None:
        pref.in_app_enabled = payload.in_app_enabled
    if payload.email_enabled is not None:
        pref.email_enabled = payload.email_enabled
    if payload.sms_enabled is not None:
        pref.sms_enabled = payload.sms_enabled
    if payload.muted_event_types is not None:
        pref.muted_event_types = sorted({e.strip() for e in payload.muted_event_types if e.strip()})
    db.commit()
    db.refresh(pref)
    return NotificationPreferenceResponse(
        in_app_enabled=pref.in_app_enabled,
        email_enabled=pref.email_enabled,
        sms_enabled=pref.sms_enabled,
        muted_event_types=list(pref.muted_event_types),
    )
