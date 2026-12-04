from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
DEV_JWT_SECRET_PLACEHOLDER = "local-dev-only-change-in-production-kisan-link-secret"


class Settings(BaseSettings):
    """Environment-backed configuration. Secrets come from the environment, never source."""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Kisan Link API"
    app_env: Literal["local", "test", "production"] = "local"
    database_url: str = "postgresql+psycopg://kisan:kisan@localhost:5432/kisan_link"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    jwt_secret_key: str = DEV_JWT_SECRET_PLACEHOLDER
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7
    cookie_secure: bool = False

    upload_storage_dir: str = str(REPO_ROOT / ".local_uploads")
    crop_id_max_bytes: int = 5 * 1024 * 1024
    crop_id_provider_mode: Literal["demo_fallback", "unavailable", "gemini_vision"] = (
        "demo_fallback"
    )
    gemini_api_key: str | None = None
    gemini_crop_id_model: str = "gemini-4-hydrogen"

    data_gov_in_api_key: str | None = None
    agmarknet_resource_id: str = "9ef84268-d588-465a-a308-a864a43d0070"

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.app_env == "production":
            if self.jwt_secret_key == DEV_JWT_SECRET_PLACEHOLDER or len(self.jwt_secret_key) < 32:
                raise ValueError(
                    "JWT_SECRET_KEY must be set to a strong >=32-char secret in production."
                )
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
