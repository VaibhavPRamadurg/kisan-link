"""Unit normalization helpers for produce price comparisons.

Only exact weight-family conversions (`g`, `kg`, `quintal`) are permitted.
Count/container units (`bunch`, `piece`, `crate`) cannot be converted to weight units
without produce-specific packaging metadata, so incompatible conversions raise
`UnitConversionError` instead of guessing.
"""

from decimal import ROUND_HALF_UP, Decimal

from app.domains.products.models import ProduceUnit

_WEIGHT_IN_GRAMS: dict[ProduceUnit, Decimal] = {
    ProduceUnit.G: Decimal("1"),
    ProduceUnit.KG: Decimal("1000"),
    ProduceUnit.QUINTAL: Decimal("100000"),
}


class UnitConversionError(ValueError):
    """Raised when produce units cannot be safely converted without guessing."""


def _coerce_unit(unit: ProduceUnit | str) -> ProduceUnit:
    if isinstance(unit, ProduceUnit):
        return unit
    try:
        return ProduceUnit(unit)
    except ValueError as exc:
        raise UnitConversionError(f"Unsupported produce unit: {unit!r}") from exc


def can_convert_units(from_unit: ProduceUnit | str, to_unit: ProduceUnit | str) -> bool:
    """Return True iff `from_unit` can be converted exactly to `to_unit`."""
    src = _coerce_unit(from_unit)
    dst = _coerce_unit(to_unit)
    if src == dst:
        return True
    return src in _WEIGHT_IN_GRAMS and dst in _WEIGHT_IN_GRAMS


def normalize_price_minor(
    price_minor: int,
    from_unit: ProduceUnit | str,
    to_unit: ProduceUnit | str,
) -> int:
    """Convert a positive minor-unit price per `from_unit` into minor units per `to_unit`.

    Uses exact `Decimal` arithmetic with `ROUND_HALF_UP`. Raises `UnitConversionError`
    if `price_minor <= 0`, if units are incompatible, or if the converted price would
    round below 1 minor unit.
    """
    if price_minor <= 0:
        raise UnitConversionError("price_minor must be strictly positive")

    src = _coerce_unit(from_unit)
    dst = _coerce_unit(to_unit)
    if src == dst:
        return price_minor

    if src not in _WEIGHT_IN_GRAMS or dst not in _WEIGHT_IN_GRAMS:
        raise UnitConversionError(
            f"Cannot convert price between incompatible units '{src.value}' and '{dst.value}'"
        )

    ratio = _WEIGHT_IN_GRAMS[dst] / _WEIGHT_IN_GRAMS[src]
    converted = (Decimal(price_minor) * ratio).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    result = int(converted)
    if result <= 0:
        raise UnitConversionError(
            f"Converted price from '{src.value}' to '{dst.value}' rounds below 1 minor unit"
        )
    return result
