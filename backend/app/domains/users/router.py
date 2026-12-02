from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.auth.dependencies import get_current_user, require_roles
from app.domains.auth.models import User, UserRole
from app.domains.users.schemas import (
    AddressCreateRequest,
    AddressResponse,
    AddressUpdateRequest,
    AdminProfileUpdateRequest,
    ProfileResponse,
    ProfileUpdateRequest,
)
from app.domains.users.service import (
    admin_override_profile,
    create_own_address,
    delete_own_address,
    get_profile_for_user,
    list_own_addresses,
    update_own_address,
    update_own_profile,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/me/profile",
    response_model=ProfileResponse,
    summary="Read the authenticated user's profile",
)
def read_my_profile(
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> ProfileResponse:
    return get_profile_for_user(db, current_user.id)


@router.patch(
    "/me/profile",
    response_model=ProfileResponse,
    summary="Update the authenticated user's profile",
)
def patch_my_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> ProfileResponse:
    return update_own_profile(db, current_user, payload)


@router.get(
    "/me/addresses",
    response_model=list[AddressResponse],
    summary="List the authenticated user's saved addresses",
)
def get_my_addresses(
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[AddressResponse]:
    return list_own_addresses(db, current_user)


@router.post(
    "/me/addresses",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a farm pickup or delivery address",
)
def post_my_address(
    payload: AddressCreateRequest,
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> AddressResponse:
    return create_own_address(db, current_user, payload)


@router.patch(
    "/me/addresses/{address_id}",
    response_model=AddressResponse,
    summary="Update one of the authenticated user's addresses",
)
def patch_my_address(
    address_id: UUID,
    payload: AddressUpdateRequest,
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> AddressResponse:
    return update_own_address(db, current_user, address_id, payload)


@router.delete(
    "/me/addresses/{address_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete one of the authenticated user's addresses",
)
def remove_my_address(
    address_id: UUID,
    current_user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> Response:
    delete_own_address(db, current_user, address_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/{user_id}/profile",
    response_model=ProfileResponse,
    summary="Admin-only audited override of another user's profile",
)
def admin_patch_user_profile(
    user_id: UUID,
    payload: AdminProfileUpdateRequest,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> ProfileResponse:
    return admin_override_profile(
        db,
        admin_user=admin_user,
        target_user_id=user_id,
        payload=payload,
    )
