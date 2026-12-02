import json

from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError

from app.core.errors import (
    AppError,
    app_error_handler,
    error_content,
    http_exception_handler,
    validation_exception_handler,
)

REQUEST = None  # handlers under test do not read the request


def test_error_content_always_includes_details_list() -> None:
    body = error_content("not_found", "Missing.")
    assert body == {"error": {"code": "not_found", "message": "Missing.", "details": []}}


def test_app_error_handler_uses_status_and_code() -> None:
    response = app_error_handler(
        REQUEST,  # type: ignore[arg-type]
        AppError(code="forbidden", message="You cannot do that.", status_code=403),
    )
    assert response.status_code == 403
    assert json.loads(response.body)["error"]["code"] == "forbidden"


def test_http_exception_maps_404_and_hides_non_string_detail() -> None:
    missing = HTTPException(status_code=404, detail="Missing route.")
    hidden_detail = HTTPException(status_code=400, detail={"secret": "nope"})
    not_found = http_exception_handler(REQUEST, missing)  # type: ignore[arg-type]
    hidden = http_exception_handler(REQUEST, hidden_detail)  # type: ignore[arg-type]

    assert json.loads(not_found.body)["error"]["code"] == "not_found"
    payload = json.loads(hidden.body)
    assert payload["error"]["message"] == "Request failed."
    assert "secret" not in hidden.body.decode()


def test_validation_handler_omits_submitted_values() -> None:
    exc = RequestValidationError(
        [
            {
                "loc": ("body", "password"),
                "msg": "Field required",
                "type": "missing",
                "input": {"password": "do-not-echo"},
            }
        ]
    )
    response = validation_exception_handler(REQUEST, exc)  # type: ignore[arg-type]
    raw = response.body.decode()
    assert response.status_code == 422
    assert "do-not-echo" not in raw
    detail = json.loads(raw)["error"]["details"][0]
    assert detail["loc"] == "body.password"
    assert detail["type"] == "missing"
