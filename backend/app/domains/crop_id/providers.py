"""Pluggable inference provider interface and truthful fallback providers.

Domain invariants:
- A real vision/ML model can be added later by implementing `CropInferenceProvider`
  without rewriting upload validation, storage, auth, product, or order code.
- Until a real model and evaluation dataset are explicitly approved, only
  `DemoFallbackCropProvider` or `UnavailableCropProvider` are active.
- No provider may make pest/disease diagnoses or agricultural treatment recommendations.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol

from app.core.config import get_settings
from app.domains.crop_id.models import CropIdentificationStatus

DEMO_FALLBACK_DISCLAIMER = (
    "Demo placeholder output only. No trained crop identification model is currently active. "
    "Do not use this output for crop diagnosis, pest/disease identification, or agricultural "
    "treatment decisions."
)

UNAVAILABLE_DISCLAIMER = (
    "Crop identification is currently unavailable because no inference provider is enabled. "
    "No diagnosis or agricultural recommendation has been made."
)

PROVIDER_ERROR_DISCLAIMER = (
    "Crop identification failed due to a temporary provider error. "
    "No diagnosis or agricultural recommendation has been made."
)


@dataclass(frozen=True)
class CropInferenceResult:
    """Structured output returned by any `CropInferenceProvider`."""

    processing_status: CropIdentificationStatus
    is_fallback: bool
    provider_name: str
    model_version: str
    predicted_crop_label: str | None
    confidence_score: Decimal | None
    disclaimer_text: str
    error_code: str | None = None
    error_message: str | None = None
    metadata: dict[str, object] = field(default_factory=dict)


class CropInferenceProvider(Protocol):
    """Protocol for pluggable crop identification inference providers."""

    provider_name: str
    model_version: str

    def identify(
        self,
        *,
        image_bytes: bytes,
        content_type: str,
        original_filename: str,
    ) -> CropInferenceResult: ...


class DemoFallbackCropProvider:
    """Unmistakable placeholder provider used when no trained model is approved."""

    provider_name = "demo_fallback"
    model_version = "demo-fallback-0.1"

    def identify(
        self,
        *,
        image_bytes: bytes,
        content_type: str,
        original_filename: str,
    ) -> CropInferenceResult:
        return CropInferenceResult(
            processing_status=CropIdentificationStatus.COMPLETED_DEMO,
            is_fallback=True,
            provider_name=self.provider_name,
            model_version=self.model_version,
            predicted_crop_label="Demo placeholder (no trained model active)",
            confidence_score=None,
            disclaimer_text=DEMO_FALLBACK_DISCLAIMER,
            metadata={
                "demo_only": True,
                "content_type": content_type,
                "size_bytes": len(image_bytes),
                "filename": original_filename,
            },
        )


class UnavailableCropProvider:
    """Honest unavailable provider used when crop identification is disabled."""

    provider_name = "unavailable"
    model_version = "none"

    def identify(
        self,
        *,
        image_bytes: bytes,
        content_type: str,
        original_filename: str,
    ) -> CropInferenceResult:
        return CropInferenceResult(
            processing_status=CropIdentificationStatus.UNAVAILABLE,
            is_fallback=True,
            provider_name=self.provider_name,
            model_version=self.model_version,
            predicted_crop_label=None,
            confidence_score=None,
            disclaimer_text=UNAVAILABLE_DISCLAIMER,
            metadata={
                "unavailable_reason": "No inference model is enabled.",
                "content_type": content_type,
                "size_bytes": len(image_bytes),
            },
        )


class DeterministicFixtureCropProvider:
    """Deterministic fixture provider for automated tests only (never real-world accuracy)."""

    provider_name = "test_fixture"
    model_version = "fixture-0.1"

    def __init__(
        self,
        *,
        label: str = "Fixture Tomato (Test Only)",
        confidence: Decimal | None = Decimal("0.500"),
    ) -> None:
        self._label = label
        self._confidence = confidence

    def identify(
        self,
        *,
        image_bytes: bytes,
        content_type: str,
        original_filename: str,
    ) -> CropInferenceResult:
        return CropInferenceResult(
            processing_status=CropIdentificationStatus.COMPLETED_DEMO,
            is_fallback=True,
            provider_name=self.provider_name,
            model_version=self.model_version,
            predicted_crop_label=self._label,
            confidence_score=self._confidence,
            disclaimer_text=(
                "Automated test fixture output only — not real-world model performance evidence."
            ),
            metadata={"fixture_only": True, "size_bytes": len(image_bytes)},
        )


def get_default_crop_provider() -> CropInferenceProvider:
    """Return the configured crop inference provider (demo fallback or unavailable)."""
    mode = get_settings().crop_id_provider_mode
    if mode == "unavailable":
        return UnavailableCropProvider()
    return DemoFallbackCropProvider()
