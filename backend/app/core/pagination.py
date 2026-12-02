"""Opaque URL-safe cursor encoding/decoding for keyset pagination."""

import base64
import json
from datetime import datetime
from uuid import UUID

from app.core.errors import AppError


def encode_timestamp_cursor(*, created_at: datetime, item_id: UUID) -> str:
    """Encode a (created_at, id) keyset tuple into an opaque URL-safe cursor."""
    payload = {"created_at": created_at.isoformat(), "id": str(item_id)}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_timestamp_cursor(cursor: str) -> tuple[datetime, UUID]:
    """Decode a cursor produced by encode_timestamp_cursor, raising 422 if malformed."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        created_at = datetime.fromisoformat(str(data["created_at"]))
        item_id = UUID(str(data["id"]))
        return created_at, item_id
    except Exception as exc:
        raise AppError(
            code="validation_error",
            message="Invalid pagination cursor.",
            status_code=422,
        ) from exc


def encode_sort_cursor(*, sort: str, sort_value: str | int, item_id: UUID) -> str:
    """Encode a (sort, sort_value, id) keyset tuple into an opaque URL-safe cursor."""
    payload = {"sort": sort, "v": sort_value, "id": str(item_id)}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_sort_cursor(cursor: str, *, expected_sort: str) -> tuple[str | int, UUID]:
    """Decode a sort-scoped keyset cursor, raising 422 if malformed or mismatched."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        if data.get("sort") != expected_sort:
            raise ValueError("Sort mismatch")
        sort_value = data["v"]
        if not isinstance(sort_value, (str, int)):
            raise ValueError("Invalid sort value")
        item_id = UUID(str(data["id"]))
        return sort_value, item_id
    except Exception as exc:
        raise AppError(
            code="validation_error",
            message="Invalid pagination cursor.",
            status_code=422,
        ) from exc
