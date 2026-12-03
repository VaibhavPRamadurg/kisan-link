"""Image intake validation for Crop Identification uploads.

Security invariants:
- Only JPEG, PNG, and WebP images are accepted, verified by magic-byte headers
  (never trusting file extension or HTTP Content-Type alone).
- Empty files and oversized files (> 5 MiB by default) are rejected safely.
- Storage keys are always generated with server-side UUIDs, never user filenames.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from app.core.errors import AppError

MAX_CROP_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MiB

ALLOWED_IMAGE_CONTENT_TYPES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class ValidatedImage:
    """Metadata produced after validating a raw uploaded image payload."""

    content_type: str
    extension: str
    file_size_bytes: int
    sha256_hex: str
    sanitized_filename: str
    storage_key: str


def detect_image_content_type(data: bytes) -> str | None:
    """Inspect magic bytes to detect JPEG, PNG, or WebP; return None otherwise."""
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def sanitize_original_filename(filename: str | None, *, fallback_ext: str) -> str:
    """Produce a safe display-only filename (never used for filesystem paths)."""
    if not filename:
        return f"crop-upload{fallback_ext}"
    base = Path(filename.replace("\\", "/")).name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        return f"crop-upload{fallback_ext}"
    return cleaned[:120]


def validate_crop_image(
    data: bytes,
    *,
    claimed_content_type: str | None,
    original_filename: str | None,
    user_id: UUID,
    max_bytes: int = MAX_CROP_IMAGE_BYTES,
) -> ValidatedImage:
    """Validate uploaded image bytes, MIME type, magic signature, and size."""
    if not data:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Uploaded image file is empty.",
        )

    if len(data) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise AppError(
            status_code=413,
            code="PAYLOAD_TOO_LARGE",
            message=f"Image exceeds the maximum allowed size of {max_mb:.1f} MiB.",
        )

    normalized_claimed: str | None = None
    if claimed_content_type:
        normalized_claimed = claimed_content_type.split(";", 1)[0].strip().lower()
        if normalized_claimed == "image/jpg":
            normalized_claimed = "image/jpeg"
        if normalized_claimed not in ALLOWED_IMAGE_CONTENT_TYPES:
            raise AppError(
                status_code=422,
                code="VALIDATION_ERROR",
                message="Unsupported image type. Allowed formats: JPEG, PNG, WebP.",
            )

    detected = detect_image_content_type(data)
    if detected is None or detected not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="File contents do not match a valid JPEG, PNG, or WebP image.",
        )

    if normalized_claimed is not None and normalized_claimed != detected:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message=(
                f"Uploaded file content ({detected}) does not match declared "
                f"Content-Type ({normalized_claimed})."
            ),
        )

    ext = ALLOWED_IMAGE_CONTENT_TYPES[detected]
    sha256_hex = hashlib.sha256(data).hexdigest()
    sanitized = sanitize_original_filename(original_filename, fallback_ext=ext)
    storage_key = f"crop-id/{user_id}/{uuid4()}{ext}"

    return ValidatedImage(
        content_type=detected,
        extension=ext,
        file_size_bytes=len(data),
        sha256_hex=sha256_hex,
        sanitized_filename=sanitized,
        storage_key=storage_key,
    )
