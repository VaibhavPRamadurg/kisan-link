"""Provider-agnostic file storage abstraction with path-traversal protection.

LocalFileStorage is used for local development and tests. A cloud object storage
backend (GCS, S3, or Supabase Storage) can replace it by implementing
`FileStorageBackend` without rewriting domain code.
"""

from pathlib import Path, PurePosixPath
from typing import Protocol

from app.core.config import get_settings


class StorageError(RuntimeError):
    """Base error for file storage failures."""


class StoragePathError(StorageError):
    """Raised when a storage key attempts path traversal or uses an invalid format."""


class FileStorageBackend(Protocol):
    """Minimal byte-oriented storage interface for uploaded media."""

    def save_bytes(self, key: str, data: bytes) -> str: ...

    def read_bytes(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None: ...

    def exists(self, key: str) -> bool: ...


class LocalFileStorage:
    """Confined filesystem storage backend rooted at `base_dir`."""

    def __init__(self, base_dir: Path | str) -> None:
        self._base_dir = Path(base_dir).resolve()

    @property
    def base_dir(self) -> Path:
        return self._base_dir

    def _resolve_key(self, key: str) -> Path:
        if not key or "\\" in key or key.startswith("/"):
            raise StoragePathError(f"Invalid storage key: {key!r}")

        posix = PurePosixPath(key)
        if posix.is_absolute() or any(part in ("", ".", "..") for part in posix.parts):
            raise StoragePathError(f"Unsafe storage key: {key!r}")

        target = (self._base_dir / Path(*posix.parts)).resolve()
        try:
            target.relative_to(self._base_dir)
        except ValueError as exc:
            raise StoragePathError(f"Storage key escapes base directory: {key!r}") from exc
        return target

    def save_bytes(self, key: str, data: bytes) -> str:
        target = self._resolve_key(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def read_bytes(self, key: str) -> bytes:
        target = self._resolve_key(key)
        if not target.is_file():
            raise FileNotFoundError(f"Stored object not found: {key!r}")
        return target.read_bytes()

    def delete(self, key: str) -> None:
        target = self._resolve_key(key)
        if target.is_file():
            target.unlink()

    def exists(self, key: str) -> bool:
        target = self._resolve_key(key)
        return target.is_file()


def get_default_storage() -> LocalFileStorage:
    """Return the configured default file storage backend."""
    return LocalFileStorage(Path(get_settings().upload_storage_dir))
