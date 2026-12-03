"""Notification preference enforcement and multi-channel dispatch service."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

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
