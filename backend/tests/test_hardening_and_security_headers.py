"""Security headers, request-ID correlation, and OpenAPI hardening tests (Phase 8.1)."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


def test_security_headers_and_request_id_on_success_and_error_responses() -> None:
    client = TestClient(app)

    # Auto-generated X-Request-ID + security headers on 200
    res_ok = client.get("/openapi.json")
    assert res_ok.status_code == 200
    assert res_ok.headers["x-content-type-options"] == "nosniff"
    assert res_ok.headers["x-frame-options"] == "DENY"
    assert res_ok.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "permissions-policy" in res_ok.headers
    assert len(res_ok.headers["x-request-id"]) >= 8

    # Safe caller X-Request-ID is preserved; unsafe characters are replaced
    res_echo = client.get("/openapi.json", headers={"X-Request-ID": "req-abc_123"})
    assert res_echo.headers["x-request-id"] == "req-abc_123"

    res_sanitized = client.get(
        "/openapi.json",
        headers={"X-Request-ID": "bad\r\nid with spaces"},
    )
    assert res_sanitized.headers["x-request-id"] != "bad\r\nid with spaces"
    assert " " not in res_sanitized.headers["x-request-id"]

    # Security headers also present on 404 errors and never leak secrets
    res_err = client.get("/api/v1/does-not-exist")
    assert res_err.status_code == 404
    assert res_err.headers["x-content-type-options"] == "nosniff"
    assert res_err.headers["x-frame-options"] == "DENY"
    settings = get_settings()
    assert settings.jwt_secret_key not in res_err.text
    assert settings.database_url not in res_err.text


def test_openapi_schema_compiles_with_all_release_domain_tags() -> None:
    schema = app.openapi()
    assert schema["info"]["title"] == get_settings().app_name
    tag_names = {tag["name"] for tag in schema.get("tags", [])}
    expected = {
        "health",
        "auth",
        "users",
        "products",
        "pricing",
        "crop-id",
        "orders",
        "payments",
        "logistics",
        "notifications",
        "admin",
        "analytics",
    }
    assert expected.issubset(tag_names)
