"""Pluggable notification channel providers (in-app active; external email/SMS disabled)."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.domains.notifications.models import (
    NotificationChannel,
    NotificationDeliveryStatus,
)


@dataclass(frozen=True)
class ChannelDeliveryResult:
    """Outcome reported by a notification channel provider."""

    channel: NotificationChannel
    provider_name: str
    status: NotificationDeliveryStatus
    detail_message: str | None = None


class NotificationChannelProvider(Protocol):
    """Protocol for pluggable notification delivery channels."""

    channel: NotificationChannel
    provider_name: str

    def send(
        self,
        *,
        user_id: UUID,
        title: str,
        body: str,
    ) -> ChannelDeliveryResult: ...


class InAppNotificationProvider:
    """Active baseline provider storing notifications in the user's Kisan Link inbox."""

    channel = NotificationChannel.IN_APP
    provider_name = "in_app_inbox"

    def send(
        self,
        *,
        user_id: UUID,
        title: str,
        body: str,
    ) -> ChannelDeliveryResult:
        _ = (user_id, title, body)
        return ChannelDeliveryResult(
            channel=self.channel,
            provider_name=self.provider_name,
            status=NotificationDeliveryStatus.DELIVERED,
            detail_message="Delivered to Kisan Link in-app inbox.",
        )


class DisabledExternalChannelProvider:
    """Truthful placeholder for unconfigured external channels (email/SMS)."""

    def __init__(self, channel: NotificationChannel) -> None:
        self.channel = channel
        self.provider_name = f"disabled_{channel.value}"

    def send(
        self,
        *,
        user_id: UUID,
        title: str,
        body: str,
    ) -> ChannelDeliveryResult:
        _ = (user_id, title, body)
        return ChannelDeliveryResult(
            channel=self.channel,
            provider_name=self.provider_name,
            status=NotificationDeliveryStatus.PROVIDER_DISABLED,
            detail_message=(
                f"External {self.channel.value} delivery is disabled until an approved "
                "provider and sender identity are configured."
            ),
        )


def get_default_channel_providers() -> dict[NotificationChannel, NotificationChannelProvider]:
    return {
        NotificationChannel.IN_APP: InAppNotificationProvider(),
        NotificationChannel.EMAIL: DisabledExternalChannelProvider(NotificationChannel.EMAIL),
        NotificationChannel.SMS: DisabledExternalChannelProvider(NotificationChannel.SMS),
    }
