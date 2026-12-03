"""Schema, template, preference enforcement, and provider tests for Phase 7.1."""

from collections.abc import Generator
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.domains.auth.models import User, UserRole
from app.domains.notifications.models import (
    NotificationChannel,
    NotificationDeliveryStatus,
)
from app.domains.notifications.service import dispatch_notification, get_or_create_preference
from app.domains.notifications.templates import render_notification_template


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with TestingSession() as db:
        yield db
    Base.metadata.drop_all(engine)
    engine.dispose()


def _make_farmer(db: Session) -> User:
    user = User(
        email=f"farmer.notif.{uuid4().hex[:6]}@kisanlink.local",
        password_hash="argon2-placeholder",
        role=UserRole.FARMER.value,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_notification_tables_registered_on_metadata() -> None:
    expected = {
        "notification_preferences",
        "notifications",
        "notification_delivery_attempts",
    }
    assert expected.issubset(set(Base.metadata.tables.keys()))


def test_templates_render_listing_moderation_and_order_updates() -> None:
    title, body = render_notification_template(
        "listing.moderated",
        {"listing_title": "Organic Tomato", "moderation_status": "approved"},
    )
    assert "Organic Tomato" in title
    assert "approved" in body

    o_title, o_body = render_notification_template(
        "order.confirmed",
        {"order_id": "12345678-aaaa-bbbb-cccc-1234567890ab"},
    )
    assert "simulated payment" in o_title.lower()
    assert "no real money" in o_body.lower()


def test_dispatch_respects_preferences_and_never_claims_disabled_external_delivery(
    db_session: Session,
) -> None:
    farmer = _make_farmer(db_session)

    # Default preference: in_app delivered; email skipped by preference
    notif, attempts = dispatch_notification(
        db_session,
        user_id=farmer.id,
        event_type="listing.moderated",
        context={"listing_title": "Red Onion", "moderation_status": "approved"},
        requested_channels=(NotificationChannel.IN_APP, NotificationChannel.EMAIL),
    )
    assert notif is not None
    by_channel = {a.channel: a.status for a in attempts}
    assert by_channel["in_app"] == NotificationDeliveryStatus.DELIVERED.value
    assert by_channel["email"] == NotificationDeliveryStatus.SKIPPED_BY_PREFERENCE.value

    # Enable email -> external provider MUST report provider_disabled (never delivered)
    pref = get_or_create_preference(db_session, farmer.id)
    pref.email_enabled = True
    db_session.commit()

    notif2, attempts2 = dispatch_notification(
        db_session,
        user_id=farmer.id,
        event_type="listing.moderated",
        context={"listing_title": "Red Onion", "moderation_status": "rejected", "reason": "Photo"},
        requested_channels=(NotificationChannel.IN_APP, NotificationChannel.EMAIL),
    )
    assert notif2 is not None
    by_channel2 = {a.channel: a.status for a in attempts2}
    assert by_channel2["in_app"] == NotificationDeliveryStatus.DELIVERED.value
    assert by_channel2["email"] == NotificationDeliveryStatus.PROVIDER_DISABLED.value

    # Mute event type -> in-app-only dispatch respects mute and returns None
    pref.muted_event_types = ["listing.moderated"]
    db_session.commit()

    muted_notif, muted_attempts = dispatch_notification(
        db_session,
        user_id=farmer.id,
        event_type="listing.moderated",
        context={"listing_title": "Muted", "moderation_status": "approved"},
        requested_channels=(NotificationChannel.IN_APP,),
    )
    assert muted_notif is None
    assert muted_attempts == []
