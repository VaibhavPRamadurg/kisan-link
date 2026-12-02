from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.errors import AppError
from app.domains.auth.models import User
from app.domains.users.models import Address, Profile
from app.domains.users.schemas import (
    AddressCreateRequest,
    AddressResponse,
    AddressUpdateRequest,
    AdminProfileUpdateRequest,
    ProfileResponse,
    ProfileUpdateRequest,
)


def _to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _serialize_profile(profile: Profile) -> ProfileResponse:
    return ProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        full_name=profile.full_name,
        phone=profile.phone,
        farm_name=profile.farm_name,
        bio=profile.bio,
        created_at=_to_utc(profile.created_at),
        updated_at=_to_utc(profile.updated_at),
    )


def _serialize_address(address: Address) -> AddressResponse:
    return AddressResponse(
        id=address.id,
        label=address.label,
        line1=address.line1,
        line2=address.line2,
        city=address.city,
        district=address.district,
        state=address.state,
        postal_code=address.postal_code,
        latitude=address.latitude,
        longitude=address.longitude,
        is_default=address.is_default,
        created_at=_to_utc(address.created_at),
        updated_at=_to_utc(address.updated_at),
    )


def get_profile_for_user(db: Session, user_id: UUID) -> ProfileResponse:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if profile is None:
        raise AppError(code="not_found", message="Profile not found.", status_code=404)
    return _serialize_profile(profile)


def update_own_profile(db: Session, user: User, payload: ProfileUpdateRequest) -> ProfileResponse:
    profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
    if profile is None:
        raise AppError(code="not_found", message="Profile not found.", status_code=404)

    for field in ("full_name", "phone", "farm_name", "bio"):
        if field in payload.model_fields_set:
            value = getattr(payload, field)
            if field == "full_name" and value is None:
                continue
            setattr(profile, field, value)

    profile.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile)


def admin_override_profile(
    db: Session,
    *,
    admin_user: User,
    target_user_id: UUID,
    payload: AdminProfileUpdateRequest,
) -> ProfileResponse:
    """Admin-only profile override. Writes an immutable audit event in the same transaction."""
    profile = db.scalar(select(Profile).where(Profile.user_id == target_user_id))
    if profile is None:
        raise AppError(code="not_found", message="Profile not found.", status_code=404)

    changed_fields: list[str] = []
    for field in ("full_name", "phone", "farm_name", "bio"):
        if field in payload.model_fields_set:
            value = getattr(payload, field)
            if field == "full_name" and value is None:
                continue
            if getattr(profile, field) != value:
                setattr(profile, field, value)
                changed_fields.append(field)

    profile.updated_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_id=admin_user.id,
        action="user.profile.admin_override",
        target_type="profile",
        target_id=profile.id,
        payload={
            "target_user_id": str(target_user_id),
            "reason": payload.reason,
            "changed_fields": changed_fields,
        },
    )
    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile)


def list_own_addresses(db: Session, user: User) -> list[AddressResponse]:
    rows = db.scalars(
        select(Address)
        .where(Address.user_id == user.id)
        .order_by(Address.is_default.desc(), Address.created_at.desc())
    ).all()
    return [_serialize_address(row) for row in rows]


def create_own_address(db: Session, user: User, payload: AddressCreateRequest) -> AddressResponse:
    if payload.is_default:
        db.execute(
            update(Address)
            .where(Address.user_id == user.id, Address.is_default.is_(True))
            .values(is_default=False, updated_at=datetime.now(UTC))
        )

    address = Address(
        user_id=user.id,
        label=payload.label,
        line1=payload.line1,
        line2=payload.line2,
        city=payload.city,
        district=payload.district,
        state=payload.state,
        postal_code=payload.postal_code,
        latitude=payload.latitude,
        longitude=payload.longitude,
        is_default=payload.is_default,
    )
    db.add(address)
    db.commit()
    db.refresh(address)
    return _serialize_address(address)


def update_own_address(
    db: Session,
    user: User,
    address_id: UUID,
    payload: AddressUpdateRequest,
) -> AddressResponse:
    """Update an owned address; returns 404 for unknown or unowned IDs."""
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if address is None:
        raise AppError(code="not_found", message="Address not found.", status_code=404)

    if payload.is_default is True:
        db.execute(
            update(Address)
            .where(
                Address.user_id == user.id,
                Address.id != address.id,
                Address.is_default.is_(True),
            )
            .values(is_default=False, updated_at=datetime.now(UTC))
        )

    non_nullable = {"label", "line1", "city", "district", "state", "postal_code", "is_default"}
    for field in (
        "label",
        "line1",
        "line2",
        "city",
        "district",
        "state",
        "postal_code",
        "latitude",
        "longitude",
        "is_default",
    ):
        if field in payload.model_fields_set:
            value = getattr(payload, field)
            if field in non_nullable and value is None:
                continue
            setattr(address, field, value)

    address.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(address)
    return _serialize_address(address)


def delete_own_address(db: Session, user: User, address_id: UUID) -> None:
    """Delete an owned address. Returns 404 for unknown or unowned IDs."""
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if address is None:
        raise AppError(code="not_found", message="Address not found.", status_code=404)

    db.delete(address)
    db.commit()
