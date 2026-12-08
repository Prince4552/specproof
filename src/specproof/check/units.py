"""Units and quantity kinds for SubmittalCheck (ARCHITECTURE §4.2).

Public API:
    to_quantity(text, *, value=None, value_max=None, unit=None, qualifier=None) -> Quantity
        Parse value(s), range, unit and qualifier from text (unless given) and fill
        kind / norm_value / norm_value_max / norm_unit in canonical units.
    normalize(q: Quantity) -> Quantity
        Recompute kind and norm_* of an existing Quantity from its value/unit.
    same_kind(a, b, *, allow_heat=False) -> bool
        True when a and b may be compared. kW/kVA/kvar never interconvert; dBA only with
        dBA; BTU/h <-> W only with allow_heat=True.
    is_heat_unit(unit) -> bool
    unit_kind(unit) -> QuantityKind | None
    normalize_voltage_system(text) -> str | None
        "480Y/277 V", "480/277", "480 V 3Ø 4W", "480Y/277VAC, 3-phase, 4-wire" -> "480Y/277V".
    CANONICAL_UNITS: dict[QuantityKind, str]

pint does the arithmetic; the alias table below decides the kind, so a conversion across
kinds (kW <-> kVA) can never happen.
"""

from __future__ import annotations

import math
import re
from functools import lru_cache

import pint

from specproof.contracts import Qualifier, Quantity, QuantityKind

CANONICAL_UNITS: dict[QuantityKind, str] = {
    QuantityKind.VOLTAGE: "V",
    QuantityKind.CURRENT: "A",
    QuantityKind.REAL_POWER: "W",
    QuantityKind.APPARENT_POWER: "VA",
    QuantityKind.REACTIVE_POWER: "var",
    QuantityKind.FREQUENCY: "Hz",
    QuantityKind.TEMPERATURE: "degC",
    QuantityKind.RATIO: "percent",
    QuantityKind.SOUND_LEVEL: "dBA",
    QuantityKind.LENGTH: "m",
    QuantityKind.MASS: "kg",
    QuantityKind.TIME: "s",
    QuantityKind.ENERGY: "Wh",
}

# canonical pint expression per kind (what norm_value is expressed in)
_PINT_CANON: dict[QuantityKind, str] = {
    QuantityKind.VOLTAGE: "volt",
    QuantityKind.CURRENT: "ampere",
    QuantityKind.REAL_POWER: "watt",
    QuantityKind.APPARENT_POWER: "volt_ampere",
    QuantityKind.REACTIVE_POWER: "volt_ampere",  # var: same dimension, kind keeps it apart
    QuantityKind.FREQUENCY: "hertz",
    QuantityKind.TEMPERATURE: "degC",
    QuantityKind.RATIO: "percent",
    QuantityKind.LENGTH: "meter",
    QuantityKind.MASS: "kilogram",
    QuantityKind.TIME: "second",
    QuantityKind.ENERGY: "watt_hour",
}

# alias (case-sensitive first, then lower-case) -> (kind, pint expression; None = opaque)
_ALIASES: dict[str, tuple[QuantityKind, str | None]] = {
    "V": (QuantityKind.VOLTAGE, "volt"),
    "VAC": (QuantityKind.VOLTAGE, "volt"),
    "VDC": (QuantityKind.VOLTAGE, "volt"),
    "kV": (QuantityKind.VOLTAGE, "kilovolt"),
    "A": (QuantityKind.CURRENT, "ampere"),
    "AMP": (QuantityKind.CURRENT, "ampere"),
    "AMPS": (QuantityKind.CURRENT, "ampere"),
    "AMPERES": (QuantityKind.CURRENT, "ampere"),
    "kA": (QuantityKind.CURRENT, "kiloampere"),
    "KA": (QuantityKind.CURRENT, "kiloampere"),
    "kAIC": (QuantityKind.CURRENT, "kiloampere"),
    "KAIC": (QuantityKind.CURRENT, "kiloampere"),
    "mA": (QuantityKind.CURRENT, "milliampere"),
    "W": (QuantityKind.REAL_POWER, "watt"),
    "kW": (QuantityKind.REAL_POWER, "kilowatt"),
    "KW": (QuantityKind.REAL_POWER, "kilowatt"),
    "MW": (QuantityKind.REAL_POWER, "megawatt"),
    "VA": (QuantityKind.APPARENT_POWER, "volt_ampere"),
    "kVA": (QuantityKind.APPARENT_POWER, "kilovolt_ampere"),
    "KVA": (QuantityKind.APPARENT_POWER, "kilovolt_ampere"),
    "MVA": (QuantityKind.APPARENT_POWER, "megavolt_ampere"),
    "var": (QuantityKind.REACTIVE_POWER, "volt_ampere"),
    "VAR": (QuantityKind.REACTIVE_POWER, "volt_ampere"),
    "kvar": (QuantityKind.REACTIVE_POWER, "kilovolt_ampere"),
    "kVAR": (QuantityKind.REACTIVE_POWER, "kilovolt_ampere"),
    "KVAR": (QuantityKind.REACTIVE_POWER, "kilovolt_ampere"),
    "Mvar": (QuantityKind.REACTIVE_POWER, "megavolt_ampere"),
    "MVAR": (QuantityKind.REACTIVE_POWER, "megavolt_ampere"),
    "BTU/h": (QuantityKind.REAL_POWER, "british_thermal_unit / hour"),
    "BTU/hr": (QuantityKind.REAL_POWER, "british_thermal_unit / hour"),
    "BTUH": (QuantityKind.REAL_POWER, "british_thermal_unit / hour"),
    "Hz": (QuantityKind.FREQUENCY, "hertz"),
    "HZ": (QuantityKind.FREQUENCY, "hertz"),
    "kHz": (QuantityKind.FREQUENCY, "kilohertz"),
    "°C": (QuantityKind.TEMPERATURE, "degC"),
    "ºC": (QuantityKind.TEMPERATURE, "degC"),
    "C": (QuantityKind.TEMPERATURE, "degC"),
    "degC": (QuantityKind.TEMPERATURE, "degC"),
    "°F": (QuantityKind.TEMPERATURE, "degF"),
    "ºF": (QuantityKind.TEMPERATURE, "degF"),
    "F": (QuantityKind.TEMPERATURE, "degF"),
    "degF": (QuantityKind.TEMPERATURE, "degF"),
    "K": (QuantityKind.TEMPERATURE, "kelvin"),
    "%": (QuantityKind.RATIO, "percent"),
    "percent": (QuantityKind.RATIO, "percent"),
    "pu": (QuantityKind.RATIO, "dimensionless"),
    "p.u.": (QuantityKind.RATIO, "dimensionless"),
    "dBA": (QuantityKind.SOUND_LEVEL, None),
    "dB(A)": (QuantityKind.SOUND_LEVEL, None),
    "DBA": (QuantityKind.SOUND_LEVEL, None),
    "m": (QuantityKind.LENGTH, "meter"),
    "mm": (QuantityKind.LENGTH, "millimeter"),
    "cm": (QuantityKind.LENGTH, "centimeter"),
    "in": (QuantityKind.LENGTH, "inch"),
    "in.": (QuantityKind.LENGTH, "inch"),
    "inch": (QuantityKind.LENGTH, "inch"),
    "inches": (QuantityKind.LENGTH, "inch"),
    '"': (QuantityKind.LENGTH, "inch"),
    "ft": (QuantityKind.LENGTH, "foot"),
    "feet": (QuantityKind.LENGTH, "foot"),
    "'": (QuantityKind.LENGTH, "foot"),
    "kg": (QuantityKind.MASS, "kilogram"),
    "lb": (QuantityKind.MASS, "pound"),
    "lbs": (QuantityKind.MASS, "pound"),
    "s": (QuantityKind.TIME, "second"),
    "sec": (QuantityKind.TIME, "second"),
    "ms": (QuantityKind.TIME, "millisecond"),
    "min": (QuantityKind.TIME, "minute"),
    "mins": (QuantityKind.TIME, "minute"),
    "minute": (QuantityKind.TIME, "minute"),
    "minutes": (QuantityKind.TIME, "minute"),
    "h": (QuantityKind.TIME, "hour"),
    "hr": (QuantityKind.TIME, "hour"),
    "hrs": (QuantityKind.TIME, "hour"),
    "hour": (QuantityKind.TIME, "hour"),
    "hours": (QuantityKind.TIME, "hour"),
    "cycles": (QuantityKind.COUNT, None),
    "Wh": (QuantityKind.ENERGY, "watt_hour"),
    "kWh": (QuantityKind.ENERGY, "kilowatt_hour"),
    "MWh": (QuantityKind.ENERGY, "megawatt_hour"),
}
_ALIASES_LOWER: dict[str, tuple[QuantityKind, str | None]] = {}
for _k, _v in _ALIASES.items():
    _ALIASES_LOWER.setdefault(_k.lower(), _v)
# ambiguous lower-case forms that must stay case-sensitive (mW vs MW, ma vs mA, ...)
for _amb in ("mw", "mva", "mvar", "mwh", "ma", "c", "f", "k"):
    _ALIASES_LOWER.pop(_amb, None)

_HEAT_RE = re.compile(r"btu", re.IGNORECASE)

_NUM = r"[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|[-+]?\.\d+"
_UNIT = r"(?:dB\s?\(A\)|BTU/hr?|p\.u\.|in\.|[°º]\s?[CF]|%|[A-Za-z]+(?:/[A-Za-z]+)?|[\"'])"
_RANGE_RE = re.compile(
    rf"(?P<a>{_NUM})\s*(?P<ua>{_UNIT})?\s*(?:–|—|-|to|through|thru)\s*(?P<b>{_NUM})\s*(?P<ub>{_UNIT})?"
)
_SINGLE_RE = re.compile(rf"(?P<a>{_NUM})\s*(?P<ua>{_UNIT})?")
_VSYS_RE = re.compile(r"(\d{2,5})\s*(Y|y)?\s*/\s*(\d{2,5})")

_QUALIFIER_WORDS: list[tuple[re.Pattern[str], Qualifier]] = [
    (re.compile(r"\btyp(?:ical(?:ly)?|\.)?\b", re.I), Qualifier.TYPICAL),
    (re.compile(r"\bnom(?:inal|\.)?\b", re.I), Qualifier.NOMINAL),
    (re.compile(r"\bup\s+to\b", re.I), Qualifier.UP_TO),
    (
        re.compile(r"≥|>=|\bmin(?:imum|\.)?\b|\bat\s+least\b|\bnot\s+less\s+than\b", re.I),
        Qualifier.MIN,
    ),
    (
        re.compile(
            r"≤|<=|\bmax(?:imum|\.)?\b|\bnot\s+(?:more\s+than|to\s+exceed|exceeding)\b|"
            r"\bno\s+more\s+than\b",
            re.I,
        ),
        Qualifier.MAX,
    ),
]


@lru_cache(maxsize=1)
def _ureg() -> pint.UnitRegistry:
    return pint.UnitRegistry()


def _to_float(s: str) -> float:
    return float(s.replace(",", ""))


def _lookup(unit: str | None) -> tuple[QuantityKind, str | None] | None:
    if not unit:
        return None
    u = re.sub(r"\s+", "", unit)
    if u in _ALIASES:
        return _ALIASES[u]
    return _ALIASES_LOWER.get(u.lower())


def unit_kind(unit: str | None) -> QuantityKind | None:
    """Quantity kind for a unit string, or None if unknown."""
    hit = _lookup(unit)
    return hit[0] if hit else None


def is_heat_unit(unit: str | None) -> bool:
    """True for heat-rejection units (BTU/h), which only convert to W when allowed."""
    return bool(unit and _HEAT_RE.search(unit))


def _convert(value: float, pint_expr: str, kind: QuantityKind) -> float:
    target = _PINT_CANON[kind]
    reg = _ureg()
    q = reg.Quantity(value, pint_expr)
    return round(float(q.to(target).magnitude), 9)


def _qualifier_from_text(text: str) -> Qualifier | None:
    for pat, qual in _QUALIFIER_WORDS:
        if pat.search(text):
            return qual
    return None


def _parse(text: str) -> tuple[float | None, float | None, str | None]:
    """(value, value_max, unit) from free text."""
    m = _RANGE_RE.search(text)
    if m:
        ua, ub = m.group("ua"), m.group("ub")
        # a dash right after a unit-less number could be a negative sign; accept as range
        if (ua is None or _lookup(ua)) and (ub is None or _lookup(ub)):
            unit = ub or ua
            return _to_float(m.group("a")), _to_float(m.group("b")), unit
    vs = _VSYS_RE.search(text)
    if vs and re.search(r"\bV|volt|Y", text):
        return float(vs.group(1)), None, "V"
    m = _SINGLE_RE.search(text)
    if not m:
        return None, None, None
    ua = m.group("ua")
    return _to_float(m.group("a")), None, (ua if ua and _lookup(ua) else None)


def to_quantity(
    text: str,
    *,
    value: float | None = None,
    value_max: float | None = None,
    unit: str | None = None,
    qualifier: Qualifier | None = None,
) -> Quantity:
    """Build a normalized Quantity; parses anything not given from `text`."""
    p_val, p_max, p_unit = _parse(text)
    if value is None:
        value, value_max = p_val, (p_max if value_max is None else value_max)
    if unit is None:
        unit = p_unit
    if qualifier is None:
        qualifier = _qualifier_from_text(text)
        if qualifier is None:
            if value_max is not None:
                qualifier = Qualifier.RANGE
            elif value is not None:
                qualifier = Qualifier.EXACT
            else:
                qualifier = Qualifier.UNSPECIFIED
    q = Quantity(text=text, value=value, value_max=value_max, unit=unit, qualifier=qualifier)
    return normalize(q)


def normalize(q: Quantity) -> Quantity:
    """Return a copy of q with kind and norm_* recomputed from value/unit (when known)."""
    hit = _lookup(q.unit)
    if hit is None:
        if q.unit is None and q.value is None:
            return q.model_copy(update={"kind": QuantityKind.TEXT}) if q.text else q
        return q
    kind, expr = hit
    update: dict[str, object] = {"kind": kind}
    if kind in CANONICAL_UNITS:
        update["norm_unit"] = CANONICAL_UNITS[kind]
    if expr is None or kind not in _PINT_CANON:
        update["norm_value"] = q.value
        update["norm_value_max"] = q.value_max
        if kind not in CANONICAL_UNITS:
            update["norm_unit"] = q.unit
    else:
        if q.value is not None:
            update["norm_value"] = _convert(q.value, expr, kind)
        if q.value_max is not None:
            update["norm_value_max"] = _convert(q.value_max, expr, kind)
    return q.model_copy(update=update)


def same_kind(a: Quantity, b: Quantity, *, allow_heat: bool = False) -> bool:
    """True when two quantities may be compared numerically."""
    ka = unit_kind(a.unit) or a.kind
    kb = unit_kind(b.unit) or b.kind
    if ka != kb:
        return False
    return not (is_heat_unit(a.unit) != is_heat_unit(b.unit) and not allow_heat)


# ---------------------------------------------------------------------------
# Voltage systems
# ---------------------------------------------------------------------------

_PHASE_RE = re.compile(r"(\d)\s*(?:Ø|ø|φ|Φ|ph\b|ph\.|phase|-phase|\s*-?\s*phase)", re.I)
_WIRE_RE = re.compile(r"(\d)\s*-?\s*(?:w\b|wire)", re.I)
_VOLT_RE = re.compile(r"(\d{2,5}(?:\.\d+)?)\s*(?:k?V|volts?)\b", re.I)


def normalize_voltage_system(text: str) -> str | None:
    """Canonical voltage-system string, or None when no system voltage is found.

    "480Y/277 V", "480/277", "480 V 3Ø 4W" and "480Y/277VAC, 3-phase, 4-wire" all give
    "480Y/277V". A 3-phase 3-wire system gives e.g. "480V 3PH 3W"; a bare voltage "480V".
    """
    if not text:
        return None
    t = text.replace(",", " ")
    vs = _VSYS_RE.search(t)
    phase_m = _PHASE_RE.search(t)
    wire_m = _WIRE_RE.search(t)
    phases = int(phase_m.group(1)) if phase_m else None
    wires = int(wire_m.group(1)) if wire_m else None
    if vs:
        hi, lo = int(vs.group(1)), int(vs.group(3))
        if hi < lo:
            hi, lo = lo, hi
        wye = bool(vs.group(2)) or abs(hi / math.sqrt(3) - lo) <= 0.02 * lo
        return f"{hi}Y/{lo}V" if wye else f"{hi}/{lo}V"
    vm = _VOLT_RE.search(t)
    if not vm:
        bare = re.fullmatch(r"\s*(\d{2,5})\s*", t)
        if not bare:
            return None
        volts = float(bare.group(1))
    else:
        volts = float(vm.group(1))
        if re.search(r"\d\s*kV", vm.group(0)):
            volts *= 1000
    v = round(volts)
    if phases == 3 and wires == 4:
        return f"{v}Y/{round(v / math.sqrt(3))}V"
    if phases is not None and wires is not None:
        return f"{v}V {phases}PH {wires}W"
    return f"{v}V"
