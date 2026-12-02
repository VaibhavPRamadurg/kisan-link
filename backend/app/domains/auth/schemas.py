import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_email(value: str) -> str:
    cleaned = value.strip().lower()
    if len(cleaned) > 320 or not EMAIL_RE.match(cleaned):
        raise ValueError("Enter a valid email address.")
    return cleaned


class RegisterRequest(BaseModel):
    """Self-registration payload. Only farmer and consumer roles may self-register."""

    email: str = Field(examples=["asha.farmer@example.com"])
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120, examples=["Asha Devi"])
    role: Literal["farmer", "consumer"] = Field(examples=["farmer"])

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned


class LoginRequest(BaseModel):
    email: str = Field(examples=["asha.farmer@example.com"])
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class UserSummary(BaseModel):
    id: UUID
    email: str
    role: Literal["farmer", "consumer", "admin"]
    is_active: bool
    full_name: str
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserSummary


class PermissionsResponse(BaseModel):
    role: Literal["farmer", "consumer", "admin"]
    capabilities: list[str]
