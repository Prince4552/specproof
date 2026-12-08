"""Generic value derivation for synthetic submittals: a requirement's op and target -> a stated
value that complies, sits on the limit, or fails. Pure functions; no case-specific values.
"""

from __future__ import annotations

import math
from typing import Literal

from specproof.contracts import Op, QuantityKind, Requirement

Mode = Literal["pass", "deep", "edge", "fail"]
NUMERIC_OPS = {Op.GE, Op.GT, Op.LE, Op.LT, Op.EQ, Op.BETWEEN, Op.SUPPORTS}
LIMIT_OPS = {Op.GE, Op.LE, Op.BETWEEN}

# Equivalent units for unit traps (multiplicative factors). Generic SI/US conversions.
UNIT_EQUIV: dict[str, tuple[str, float]] = {
    "kA": ("A", 1000.0),
    "A": ("kA", 0.001),
    "kVA": ("MVA", 0.001),
    "MVA": ("kVA", 1000.0),
    "kW": ("MW", 0.001),
    "MW": ("kW", 1000.0),
    "V": ("kV", 0.001),
    "kV": ("V", 1000.0),
    "min": ("s", 60.0),
    "s": ("min", 1 / 60),
    "kg": ("lb", 2.20462),
    "lb": ("kg", 0.453592),
    "mm": ("in", 1 / 25.4),
    "in": ("mm", 25.4),
    "m": ("ft", 3.28084),
    "kWh": ("MWh", 0.001),
}
# Real <-> apparent power units for kind traps.
KIND_SWAP: dict[str, str] = {
    "kVA": "kW",
    "VA": "W",
    "MVA": "MW",
    "kW": "kVA",
    "W": "VA",
    "MW": "MVA",
}
UNIT_DISPLAY: dict[str, str] = {"degC": "°C", "degF": "°F", "percent": "%"}


def is_numeric(req: Requirement) -> bool:
    """True when the requirement compares a numeric target."""
    return req.op in NUMERIC_OPS and req.target is not None and req.target.value is not None


def round_sig(x: float, sig: int = 3) -> float:
    """Round to `sig` significant digits."""
    if x == 0 or not math.isfinite(x):
        return x
    return round(x, sig - math.floor(math.log10(abs(x))) - 1)


def fmt_num(x: float) -> str:
    """Plain decimal text without trailing zeros or exponent."""
    text = f"{x:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def fmt_qty(value: float, unit: str | None) -> str:
    """'500 kVA', '96.5 %', '0.995'."""
    if unit is None:
        return fmt_num(value)
    return f"{fmt_num(value)} {UNIT_DISPLAY.get(unit, unit)}"


def _cap(req: Requirement) -> float | None:
    t = req.target
    assert t is not None and t.value is not None
    if t.unit in ("%", "percent"):
        return 100.0
    if t.kind == QuantityKind.RATIO and t.unit is None and 0 < t.value <= 1:
        return 1.0
    return None


def _step(req: Requirement, frac: float) -> float:
    t = req.target
    assert t is not None and t.value is not None
    step = abs(t.value) * frac or frac * 10
    if t.kind == QuantityKind.COUNT:
        step = max(1.0, round(step))
    return step


def _fix(req: Requirement, x: float) -> float:
    assert req.target is not None
    return float(round(x)) if req.target.kind == QuantityKind.COUNT else round_sig(x)


def numeric_value(req: Requirement, mode: Mode) -> tuple[float, float | None]:
    """Stated (value, value_max) for `mode`; value_max only for capability ranges (supports)."""
    t = req.target
    assert t is not None and t.value is not None
    v, vm = t.value, t.value_max
    frac = {"pass": 0.1, "deep": 0.25, "edge": 0.0, "fail": 0.1}[mode]
    cap = _cap(req)
    if req.op in (Op.GE, Op.GT, Op.LE, Op.LT):
        if mode == "edge":
            return v, None
        up = req.op in (Op.GE, Op.GT)
        if cap is not None and up:
            inside = (cap - v) * (0.5 if mode == "pass" else 0.8)
            delta = inside if mode != "fail" else -max(cap - v, abs(v) * 0.02)
            return round_sig(v + delta, 4), None
        step = _step(req, frac)
        sign = 1 if up else -1
        return _fix(req, v + (sign * step if mode != "fail" else -sign * step)), None
    if req.op == Op.EQ:
        if mode != "fail":
            return v, None
        if t.kind == QuantityKind.FREQUENCY and v in (50, 60):
            return (60.0 if v == 50 else 50.0), None
        return _fix(req, v * 1.2), None
    if req.op == Op.BETWEEN:
        hi = vm if vm is not None else v
        if mode == "edge":
            return v, None
        if mode == "fail":
            return _fix(req, hi + max((hi - v) * 0.5, abs(hi) * 0.05)), None
        return _fix(req, v + (hi - v) * (0.5 if mode == "pass" else 0.3)), None
    # SUPPORTS: a stated capability range that must include the required point or range.
    hi = vm if vm is not None else v
    if mode == "edge":
        return v, hi
    if mode == "fail":
        top = hi - abs(hi) * 0.03 if vm is not None else v * 1.2
        return _fix(req, v + abs(v) * 0.03), _fix(req, top)
    f = 0.05 if mode == "pass" else 0.1
    return _fix(req, v - abs(v) * f), _fix(req, hi + abs(hi) * f)


def numeric_text(req: Requirement, mode: Mode, unit: str | None = None) -> str:
    """Stated value text for `mode`, optionally converted to an equivalent `unit`."""
    assert req.target is not None
    v, vm = numeric_value(req, mode)
    u = req.target.unit
    if unit is not None and u in UNIT_EQUIV and UNIT_EQUIV[u][0] == unit:
        k = UNIT_EQUIV[u][1]
        v, vm, u = round_sig(v * k, 4), (round_sig(vm * k, 4) if vm is not None else None), unit
    elif unit == "degF" and u == "degC":
        v = round_sig(v * 9 / 5 + 32, 4)
        vm = round_sig(vm * 9 / 5 + 32, 4) if vm is not None else None
        u = "degF"
    elif unit is not None:
        u = unit
    if vm is not None:
        return f"{fmt_qty(v, u)} to {fmt_qty(vm, u)}"
    return fmt_qty(v, u)


def equivalent_unit(req: Requirement) -> str | None:
    """Another unit that states the same quantity, if one is known."""
    if not is_numeric(req) or req.target is None or req.target.unit is None:
        return None
    if req.target.unit == "degC":
        return "degF"
    pair = UNIT_EQUIV.get(req.target.unit)
    return pair[0] if pair else None
