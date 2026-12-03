"""Pydantic schemas for Notification Inbox and Preferences APIs."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

EXTERNAL_CHANNELS_NOTE = (
    "In-app notifications are active. External email and SMS providers are currently disabled "
    "and will not send messages until explicitly approved and configured."
)


class NotificationResponse(BaseModel):
    id: UUID
    event_type: str
    title: str
    body: str
    metadata_json: dict[str, Any]
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    unread_count: int
    next_cursor: str | None


class NotificationPreferenceResponse(BaseModel):
    in_app_enabled: bool
    email_enabled: bool
    sms_enabled: bool
    muted_event_types: list[str]
    external_channels_note: str = EXTERNAL_CHANNELS_NOTE


class NotificationPreferenceUpdateRequest(BaseModel):
    in_app_enabled: bool | None = None
    email_enabled: bool | None = None
    sms_enabled: bool | None = None
    muted_event_types: list[str] | None = Field(default=None, max_length=50)
