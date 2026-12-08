"""Unit parsing into `Quantity` + `QuantityKind` (ARCHITECTURE §4.2).

The kind comes from the unit symbol, decided by code. Real power (W), apparent power (VA) and
reactive power (var) share a dimension in pint, so they are told apart by symbol and are never
converted into each other. pint converts only within one kind, into a canonical unit.
"""

from __future__ import annotations

import re
from functools import lru_cache

import pint

from specproof.contracts import Qualifier, Quantity, QuantityKind

# (pattern on the cleaned unit, kind, pint unit expression or None, canonical unit)
_UNIT_TABLE: list[tuple[str, QuantityKind, str | None, str]] = [
    (r"^(k|m)?var$", QuantityKind.REACTIVE_POWER, None, "var"),
    (r"^(k|m)?va$", QuantityKind.APPARENT_POWER, None, "VA"),
    (r"^(k|m)?w$", QuantityKind.REAL_POWER, None, "W"),
    (r"^(hp|horsepower)$", QuantityKind.REAL_POWER, "hp", "W"),
    (r"^(btu/h|btu/hr|btuh)$", QuantityKind.REAL_POWER, "BTU/hour", "W"),
    (r"^(k)?v(ac|dc)?$|^volts?( ac| dc)?$|^kilovolts?$", QuantityKind.VOLTAGE, None, "V"),
    (r"^(k)?a$|^amperes?$|^amps?$|^ka$|^kiloamperes?$", QuantityKind.CURRENT, None, "A"),
    (r"^(k|m)?hz$|^hertz$", QuantityKind.FREQUENCY, None, "Hz"),
    (r"^(%|percent|pct)$", QuantityKind.RATIO, None, "percent"),
    (r"^(pf|power factor)$", QuantityKind.RATIO, None, "pf"),
    (r"^(dba|db\(a\)|db)$", QuantityKind.SOUND_LEVEL, None, "dBA"),
    (r"^(°c|degc|degrees c|deg c|c)$", QuantityKind.TEMPERATURE, "degC", "degC"),
    (r"^(°f|degf|degrees f|deg f|f)$", QuantityKind.TEMPERATURE, "degF", "degC"),
    (r"^(mm|cm|m|km|in|inch|inches|ft|feet|foot|meters?|millimeters?)$", QuantityKind.LENGTH,
     "", "m"),
    (r"^(kg|g|lb|lbs|pounds?|kilograms?)$", QuantityKind.MASS, "", "kg"),
    (r"^(ms|s|sec|seconds?|min|minutes?|h|hr|hours?|cycles?)$", QuantityKind.TIME, "", "s"),
    (r"^(wh|kwh|mwh)$", QuantityKind.ENERGY, None, "Wh"),
]  # fmt: skip

_PREFIX = {"k": 1e3, "m": 1e6}


@lru_cache(maxsize=1)
def _ureg() -> pint.UnitRegistry:
    return pint.UnitRegistry()


def _clean(unit: str) -> str:
    u = unit.strip().lower().replace("º", "°").replace("deg.", "deg")
    u = re.sub(r"\s+", " ", u)
    return u.rstrip(".")


def unit_kind(unit: str | None) -> QuantityKind:
    """Kind for a unit symbol, OTHER when unknown."""
    if not unit:
        return QuantityKind.OTHER
    u = _clean(unit)
    for pat, kind, _, _ in _UNIT_TABLE:
        if re.match(pat, u):
            return kind
    return QuantityKind.OTHER


def _scale(value: float, unit: str) -> tuple[float, str] | None:
    """Convert to the canonical unit within one kind; None if not convertible."""
    u = _clean(unit)
    for pat, kind, pint_expr, canon in _UNIT_TABLE:
        if not re.match(pat, u):
            continue
        if kind in (QuantityKind.RATIO, QuantityKind.SOUND_LEVEL):
            return value, canon
        if (
            kind
            in (
                QuantityKind.REAL_POWER,
                QuantityKind.APPARENT_POWER,
                QuantityKind.REACTIVE_POWER,
                QuantityKind.ENERGY,
            )
            and pint_expr is None
        ):
            factor = _PREFIX.get(u[0], 1.0) if len(u) > len(canon) else 1.0
            return value * factor, canon
        if kind in (QuantityKind.VOLTAGE, QuantityKind.CURRENT, QuantityKind.FREQUENCY):
            kilo = (u.startswith("k") and not u.startswith("kil")) or u.startswith("kilo")
            mega = u.startswith("mhz")
            return value * (1e6 if mega else 1e3 if kilo else 1.0), canon
        expr = pint_expr or u.replace("inches", "inch").replace("lbs", "lb")
        expr = {"sec": "s", "hr": "hour", "in": "inch", "feet": "foot"}.get(expr, expr)
        if u.startswith("cycle"):
            return value / 60.0, "s"  # 60 Hz cycles
        try:
            q = _ureg().Quantity(value, expr)
            return round(float(q.to(canon).magnitude), 9), canon
        except (pint.errors.PintError, ValueError, AttributeError):
            return None
    return None


def to_quantity(
    text: str,
    value: float | None,
    value_max: float | None,
    unit: str | None,
    qualifier: Qualifier = Qualifier.UNSPECIFIED,
    kind_hint: QuantityKind | None = None,
) -> Quantity:
    """Build a `Quantity` with canonical values; code decides the kind from the unit."""
    kind = unit_kind(unit)
    if kind == QuantityKind.OTHER and kind_hint is not None and value is not None:
        kind = kind_hint
    if value is None and value_max is None:
        kind = kind if unit else (kind_hint or QuantityKind.TEXT)
    q = Quantity(text=text, value=value, value_max=value_max, unit=unit, kind=kind,
                 qualifier=qualifier)  # fmt: skip
    if unit and value is not None:
        conv = _scale(value, unit)
        if conv is not None:
            q.norm_value, q.norm_unit = conv
            if value_max is not None:
                conv_max = _scale(value_max, unit)
                q.norm_value_max = conv_max[0] if conv_max else None
    elif value is not None and kind == QuantityKind.COUNT:
        q.norm_value, q.norm_unit = value, "count"
    return q
