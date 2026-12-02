import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.health import probe_database
from app.main import app

client = TestClient(app)


def test_unknown_route_uses_error_envelope() -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["error"]["details"] == []


def test_openapi_lists_health_and_hides_database_url() -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    document = response.json()
    assert "/api/v1/health" in document["paths"]
    serialized = json.dumps(document)
    assert "postgresql" not in serialized
    assert "kisan:kisan" not in serialized


def test_health_reports_live_database_status() -> None:
    response = client.get("/api/v1/health")
    body = response.json()
    assert response.status_code == 200, body
    assert body == {
        "status": "ok",
        "service": "kisan-link-api",
        "environment": body["environment"],
        "database": "ok",
        "version": body["version"],
    }
    assert body["environment"] in {"local", "test", "production"}
    assert isinstance(body["version"], str) and body["version"]


def test_probe_reports_unavailable_without_leaking_when_port_is_closed() -> None:
    engine = create_engine(
        "postgresql+psycopg://kisan:kisan@127.0.0.1:1/kisan_link",
        connect_args={"connect_timeout": 2},
    )
    with Session(engine) as session:
        assert probe_database(session) == "unavailable"
