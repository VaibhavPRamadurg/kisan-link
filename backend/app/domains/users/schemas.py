from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


def _clean_optional_text(value: str | None, max_len: int) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        raise ValueError(f"Must be at most {max_len} characters.")
    return cleaned


class ProfileResponse(BaseModel):
    id: UUID
    user_id: UUID
    full_name: str
    phone: str | None
    farm_name: str | None
    bio: str | None
    created_at: datetime
    updated_at: datetime


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=32)
    farm_name: str | None = Field(default=None, max_length=160)
    bio: str | None = Field(default=None, max_length=1000)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return _clean_optional_text(value, 32)

    @field_validator("farm_name")
    @classmethod
    def validate_farm_name(cls, value: str | None) -> str | None:
        return _clean_optional_text(value, 160)

    @field_validator("bio")
    @classmethod
    def validate_bio(cls, value: str | None) -> str | None:
        return _clean_optional_text(value, 1000)


class AdminProfileUpdateRequest(ProfileUpdateRequest):
    reason: str = Field(min_length=3, max_length=300)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("A brief audit reason is required.")
        return cleaned


class AddressResponse(BaseModel):
    id: UUID
    label: str
    line1: str
    line2: str | None
    city: str
    district: str
    state: str
    postal_code: str
    latitude: Decimal | None
    longitude: Decimal | None
    is_default: bool
    created_at: datetime
    updated_at: datetime


class AddressCreateRequest(BaseModel):
    label: str = Field(min_length=1, max_length=64, examples=["Main Farm"])
    line1: str = Field(min_length=2, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    district: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=1, max_length=100)
    postal_code: str = Field(min_length=3, max_length=20)
    latitude: Decimal | None = Field(default=None, ge=Decimal("-90"), le=Decimal("90"))
    longitude: Decimal | None = Field(default=None, ge=Decimal("-180"), le=Decimal("180"))
    is_default: bool = False

    @field_validator("label", "line1", "city", "district", "state", "postal_code")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("line2")
    @classmethod
    def strip_line2(cls, value: str | None) -> str | None:
        return _clean_optional_text(value, 200)

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> "AddressCreateRequest":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Provide both latitude and longitude, or leave both empty.")
        return self


class AddressUpdateRequest(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=64)
    line1: str | None = Field(default=None, min_length=2, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, min_length=1, max_length=100)
    district: str | None = Field(default=None, min_length=1, max_length=100)
    state: str | None = Field(default=None, min_length=1, max_length=100)
    postal_code: str | None = Field(default=None, min_length=3, max_length=20)
    latitude: Decimal | None = Field(default=None, ge=Decimal("-90"), le=Decimal("90"))
    longitude: Decimal | None = Field(default=None, ge=Decimal("-180"), le=Decimal("180"))
    is_default: bool | None = None

    @field_validator("label", "line1", "city", "district", "state", "postal_code")
    @classmethod
    def strip_optional_required(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("line2")
    @classmethod
    def strip_line2(cls, value: str | None) -> str | None:
        return _clean_optional_text(value, 200)

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> "AddressUpdateRequest":
        lat_set = "latitude" in self.model_fields_set
        lng_set = "longitude" in self.model_fields_set
        if lat_set != lng_set:
            raise ValueError("Update both latitude and longitude together.")
        if lat_set and ((self.latitude is None) != (self.longitude is None)):
            raise ValueError("Provide both latitude and longitude, or clear both together.")
        return self
