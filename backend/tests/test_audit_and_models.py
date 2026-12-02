from unittest.mock import MagicMock
from uuid import uuid4

from app.core.audit import AuditEvent, record_audit_event
from app.core.database import Base
from app.domains.auth import models as _auth_models  # noqa: F401
from app.domains.users import models as _user_models  # noqa: F401


def test_identity_and_audit_tables_registered_on_metadata() -> None:
    tables = set(Base.metadata.tables.keys())
    assert {"users", "refresh_sessions", "profiles", "addresses", "audit_events"}.issubset(tables)

    address_cols = set(Base.metadata.tables["addresses"].columns.keys())
    assert {"latitude", "longitude", "district", "state", "postal_code"}.issubset(address_cols)


def test_record_audit_event_stages_event_on_session() -> None:
    db = MagicMock()
    actor = uuid4()
    target = uuid4()

    event = record_audit_event(
        db,
        actor_id=actor,
        action="user.profile.admin_update",
        target_type="profile",
        target_id=target,
        payload={"changed_fields": ["full_name"]},
    )

    assert isinstance(event, AuditEvent)
    assert event.actor_id == actor
    assert event.action == "user.profile.admin_update"
    assert event.target_type == "profile"
    assert event.target_id == str(target)
    assert event.payload_json == {"changed_fields": ["full_name"]}
    db.add.assert_called_once_with(event)
