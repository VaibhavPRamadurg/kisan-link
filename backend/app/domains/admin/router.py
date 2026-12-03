"""Admin-only operational user directory and audit log search routes.

Privacy invariant: operational user rows expose only role, active status, display name,
and farm name — never password hashes, phone numbers, or street addresses.
"""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.audit import AuditEvent
from app.core.database import get_db
from app.core.pagination import decode_timestamp_cursor, encode_timestamp_cursor
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.users.models import Profile

router = APIRouter(prefix="/admin", tags=["admin"])


class AdminUserSummary(BaseModel):
    id: UUID
    role: UserRole
    is_active: bool
    full_name: str | None
    farm_name: str | None
    created_at: datetime


class AdminUserListResponse(BaseModel):
    items: list[AdminUserSummary]


class AuditEventResponse(BaseModel):
    id: UUID
    actor_id: UUID | None
    action: str
    target_type: str
    target_id: str
    payload_json: dict[str, Any]
    created_at: datetime


class AuditEventListResponse(BaseModel):
    items: list[AuditEventResponse]
    next_cursor: str | None


@router.get(
    "/users",
    response_model=AdminUserListResponse,
    summary="List platform users with minimal operational fields (Admin only)",
)
def admin_list_users(
    _admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    role: Annotated[UserRole | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> AdminUserListResponse:
    stmt = (
        select(User, Profile)
        .outerjoin(Profile, Profile.user_id == User.id)
        .order_by(User.created_at.desc(), User.id.desc())
        .limit(limit)
    )
    if role is not None:
        stmt = stmt.where(User.role == role.value)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    rows = list(db.execute(stmt).all())
    return AdminUserListResponse(
        items=[
            AdminUserSummary(
                id=u.id,
                role=UserRole(u.role),
                is_active=u.is_active,
                full_name=p.full_name if p is not None else None,
                farm_name=p.farm_name if p is not None else None,
                created_at=u.created_at,
            )
            for u, p in rows
        ]
    )


@router.get(
    "/audit-events",
    response_model=AuditEventListResponse,
    summary="Search immutable audit events (Admin only, cursor-paginated)",
)
def admin_list_audit_events(
    _admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    action: Annotated[str | None, Query(max_length=100)] = None,
    target_type: Annotated[str | None, Query(max_length=64)] = None,
    actor_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    cursor: Annotated[str | None, Query()] = None,
) -> AuditEventListResponse:
    stmt = select(AuditEvent)
    if action and action.strip():
        stmt = stmt.where(AuditEvent.action.ilike(f"%{action.strip()}%"))
    if target_type and target_type.strip():
        stmt = stmt.where(AuditEvent.target_type == target_type.strip())
    if actor_id is not None:
        stmt = stmt.where(AuditEvent.actor_id == actor_id)

    if cursor is not None:
        cursor_created_at, cursor_id = decode_timestamp_cursor(cursor)
        stmt = stmt.where(
            or_(
                AuditEvent.created_at < cursor_created_at,
                and_(
                    AuditEvent.created_at == cursor_created_at,
                    AuditEvent.id < cursor_id,
                ),
            )
        )

    stmt = stmt.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(limit + 1)
    rows = list(db.scalars(stmt).all())
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    next_cursor = (
        encode_timestamp_cursor(created_at=page_rows[-1].created_at, item_id=page_rows[-1].id)
        if has_more and page_rows
        else None
    )
    return AuditEventListResponse(
        items=[
            AuditEventResponse(
                id=e.id,
                actor_id=e.actor_id,
                action=e.action,
                target_type=e.target_type,
                target_id=e.target_id,
                payload_json=dict(e.payload_json),
                created_at=e.created_at,
            )
            for e in page_rows
        ],
        next_cursor=next_cursor,
    )
