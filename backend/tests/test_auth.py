from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.domains.auth.router import REFRESH_COOKIE_NAME
from app.main import app


@pytest.fixture
def auth_client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_register_farmer_and_me_flow(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "Asha.Farmer@Example.com",
            "password": "StrongPassword123!",
            "full_name": "Asha Devi",
            "role": "farmer",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "asha.farmer@example.com"
    assert body["user"]["role"] == "farmer"
    assert body["user"]["full_name"] == "Asha Devi"
    assert "password_hash" not in body["user"]
    assert REFRESH_COOKIE_NAME in response.cookies

    me = auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "asha.farmer@example.com"


def test_register_rejects_duplicate_email_and_admin_self_signup(auth_client: TestClient) -> None:
    payload = {
        "email": "ravi.consumer@example.com",
        "password": "StrongPassword123!",
        "full_name": "Ravi Kumar",
        "role": "consumer",
    }
    first = auth_client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    duplicate = auth_client.post("/api/v1/auth/register", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "conflict"

    admin_attempt = auth_client.post(
        "/api/v1/auth/register",
        json={**payload, "email": "admin@example.com", "role": "admin"},
    )
    assert admin_attempt.status_code == 422
    assert admin_attempt.json()["error"]["code"] == "validation_error"


def test_register_weak_password_does_not_echo_secret(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@example.com",
            "password": "pw99x",
            "full_name": "Weak Pass",
            "role": "consumer",
        },
    )
    assert response.status_code == 422
    assert "pw99x" not in response.text


def test_login_valid_and_generic_invalid_errors(auth_client: TestClient) -> None:
    auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "meera@example.com",
            "password": "CorrectPassword123!",
            "full_name": "Meera Patel",
            "role": "farmer",
        },
    )

    ok = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "MEERA@example.com", "password": "CorrectPassword123!"},
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == "meera@example.com"

    wrong_pw = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "meera@example.com", "password": "WrongPassword999!"},
    )
    unknown_email = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword999!"},
    )

    assert wrong_pw.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_pw.json()["error"]["message"] == unknown_email.json()["error"]["message"]


def test_refresh_rotation_replay_detection_and_logout(auth_client: TestClient) -> None:
    reg = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "rotate@example.com",
            "password": "RotatePassword123!",
            "full_name": "Rotate User",
            "role": "consumer",
        },
    )
    assert reg.status_code == 201
    first_cookie = reg.cookies[REFRESH_COOKIE_NAME]

    # Rotate once
    refreshed = auth_client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200
    second_cookie = refreshed.cookies[REFRESH_COOKIE_NAME]
    assert second_cookie != first_cookie

    # Replaying the old rotated token must fail and revoke active sessions
    auth_client.cookies.set(REFRESH_COOKIE_NAME, first_cookie)
    replay = auth_client.post("/api/v1/auth/refresh")
    assert replay.status_code == 401

    # Because replay revoked active sessions, the second cookie must now also fail
    auth_client.cookies.set(REFRESH_COOKIE_NAME, second_cookie)
    after_replay = auth_client.post("/api/v1/auth/refresh")
    assert after_replay.status_code == 401

    # Fresh login followed by logout revokes the session cleanly
    login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "rotate@example.com", "password": "RotatePassword123!"},
    )
    assert login.status_code == 200
    logout = auth_client.post("/api/v1/auth/logout")
    assert logout.status_code == 204
    post_logout_refresh = auth_client.post("/api/v1/auth/refresh")
    assert post_logout_refresh.status_code == 401


def test_me_requires_valid_bearer_token(auth_client: TestClient) -> None:
    no_auth = auth_client.get("/api/v1/auth/me")
    assert no_auth.status_code == 401
    assert no_auth.json()["error"]["code"] == "unauthenticated"

    bad_auth = auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert bad_auth.status_code == 401
