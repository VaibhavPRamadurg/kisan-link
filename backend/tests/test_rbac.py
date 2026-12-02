from collections.abc import Generator

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.errors import AppError, app_error_handler
from app.core.security import create_access_token, hash_password
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.auth.router import router as auth_router
from app.domains.users.models import Profile


@pytest.fixture
def rbac_env() -> Generator[tuple[TestClient, dict[str, str]], None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    test_app = FastAPI()
    test_app.add_exception_handler(AppError, app_error_handler)
    test_app.include_router(auth_router, prefix="/api/v1")

    @test_app.get("/api/v1/_rbac/farmer-only")
    def farmer_only(
        user: User = Depends(require_roles(UserRole.FARMER)),  # noqa: B008
    ) -> dict[str, str]:
        return {"role": user.role}

    @test_app.get("/api/v1/_rbac/consumer-only")
    def consumer_only(
        user: User = Depends(require_roles(UserRole.CONSUMER)),  # noqa: B008
    ) -> dict[str, str]:
        return {"role": user.role}

    @test_app.get("/api/v1/_rbac/admin-only")
    def admin_only(
        user: User = Depends(require_roles(UserRole.ADMIN)),  # noqa: B008
    ) -> dict[str, str]:
        return {"role": user.role}

    @test_app.get("/api/v1/_rbac/farmer-or-admin")
    def farmer_or_admin(
        user: User = Depends(require_roles(UserRole.FARMER, UserRole.ADMIN)),  # noqa: B008
    ) -> dict[str, str]:
        return {"role": user.role}

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = override_get_db

    tokens: dict[str, str] = {}
    with TestingSession() as db:
        for role in (UserRole.FARMER, UserRole.CONSUMER, UserRole.ADMIN):
            user = User(
                email=f"{role.value}@example.com",
                password_hash=hash_password("TestPassword123!"),
                role=role.value,
                is_active=True,
            )
            db.add(user)
            db.flush()
            db.add(Profile(user_id=user.id, full_name=f"{role.value.title()} User"))
            tokens[role.value] = create_access_token(user_id=user.id, role=role.value)
        db.commit()

    try:
        with TestClient(test_app) as client:
            yield client, tokens
    finally:
        test_app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.mark.parametrize(
    ("path", "caller", "expected_status"),
    [
        ("/api/v1/_rbac/farmer-only", None, 401),
        ("/api/v1/_rbac/farmer-only", "farmer", 200),
        ("/api/v1/_rbac/farmer-only", "consumer", 403),
        ("/api/v1/_rbac/farmer-only", "admin", 403),
        ("/api/v1/_rbac/consumer-only", None, 401),
        ("/api/v1/_rbac/consumer-only", "farmer", 403),
        ("/api/v1/_rbac/consumer-only", "consumer", 200),
        ("/api/v1/_rbac/consumer-only", "admin", 403),
        ("/api/v1/_rbac/admin-only", None, 401),
        ("/api/v1/_rbac/admin-only", "farmer", 403),
        ("/api/v1/_rbac/admin-only", "consumer", 403),
        ("/api/v1/_rbac/admin-only", "admin", 200),
        ("/api/v1/_rbac/farmer-or-admin", "farmer", 200),
        ("/api/v1/_rbac/farmer-or-admin", "consumer", 403),
        ("/api/v1/_rbac/farmer-or-admin", "admin", 200),
    ],
)
def test_require_roles_matrix(
    rbac_env: tuple[TestClient, dict[str, str]],
    path: str,
    caller: str | None,
    expected_status: int,
) -> None:
    client, tokens = rbac_env
    headers = {"Authorization": f"Bearer {tokens[caller]}"} if caller else {}
    response = client.get(path, headers=headers)

    assert response.status_code == expected_status
    if expected_status == 401:
        assert response.json()["error"]["code"] == "unauthenticated"
    elif expected_status == 403:
        assert response.json()["error"]["code"] == "forbidden"


def test_permissions_endpoint_returns_role_specific_capabilities(
    rbac_env: tuple[TestClient, dict[str, str]],
) -> None:
    client, tokens = rbac_env

    anon = client.get("/api/v1/auth/permissions")
    assert anon.status_code == 401

    farmer = client.get(
        "/api/v1/auth/permissions",
        headers={"Authorization": f"Bearer {tokens['farmer']}"},
    )
    assert farmer.status_code == 200
    assert "listings:write_own" in farmer.json()["capabilities"]
    assert "listings:moderate_audited" not in farmer.json()["capabilities"]

    admin = client.get(
        "/api/v1/auth/permissions",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
    )
    assert admin.status_code == 200
    assert "listings:moderate_audited" in admin.json()["capabilities"]
    assert "orders:place_simulated" not in admin.json()["capabilities"]
