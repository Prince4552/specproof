"""Seams to the core-rule modules owned by Lane B1 (units, compare, confidence, stamp, schedule).

Everything SubmittalCheck needs from those modules goes through this file, so the pipeline has
one place to adapt when their signatures settle. While a module is absent, the minimal
stand-in in `_fallback.py` is used.
"""

from __future__ import annotations

from typing import Any

from specproof.check import _fallback
from specproof.contracts import Qualifier, Quantity, QuantityKind, Stamp

__all__ = ["Stamp"]


def _pick(module: str, name: str) -> Any:
    try:
        mod = __import__(module, fromlist=[name])
        return getattr(mod, name)
    except (ImportError, AttributeError):
        return getattr(_fallback, name)


def make_quantity(
    *,
    text: str,
    value: float | None,
    value_max: float | None,
    unit: str | None,
    qualifier: Qualifier,
    kind_hint: str | None,
) -> Quantity:
    """A `Quantity` with canonical units filled by `check.units.to_quantity`."""
    to_quantity = _pick("specproof.check.units", "to_quantity")
    q: Quantity = to_quantity(
        text=text, value=value, value_max=value_max, unit=unit, qualifier=qualifier
    )
    if q.kind == QuantityKind.OTHER and value is None and kind_hint == QuantityKind.TEXT.value:
        q = q.model_copy(update={"kind": QuantityKind.TEXT})
    return q


def best(req: Any, attrs: Any, *, condition_sensitive: bool = False) -> Any:
    return _pick("specproof.check.compare", "best")(
        req, attrs, condition_sensitive=condition_sensitive
    )


def quote_factor(score: float) -> float:
    return float(_pick("specproof.check.confidence", "quote_factor")(score))


def rule_confidence(
    match_score: float, factors: dict[str, float], variant_factor: float = 1.0
) -> tuple[float, dict[str, float]]:
    fn = _pick("specproof.check.confidence", "rule_confidence")
    c, f = fn(match_score, factors, variant_factor)
    return float(c), dict(f)


def judge_confidence(agreement: float, q: float) -> tuple[float, dict[str, float]]:
    c, f = _pick("specproof.check.confidence", "judge_confidence")(agreement, q)
    return float(c), dict(f)


def missing_confidence(text_coverage: float, salience: float) -> tuple[float, dict[str, float]]:
    c, f = _pick("specproof.check.confidence", "missing_confidence")(text_coverage, salience)
    return float(c), dict(f)


def apply_threshold(verdict: Any, confidence: float, tau: float, flags: list[str]) -> Any:
    return _pick("specproof.check.confidence", "apply_threshold")(verdict, confidence, tau, flags)


def load_tau() -> float:
    return float(_pick("specproof.check.confidence", "load_tau")())


def stamp_for(findings: Any, requirements: Any) -> tuple[Stamp, bool, float]:
    s, p, c = _pick("specproof.check.stamp", "stamp_for")(findings, requirements)
    return Stamp(s), bool(p), float(c)


def comments_for(findings: Any, requirements: Any) -> Any:
    return _pick("specproof.check.stamp", "comments_for")(findings, requirements)


def schedule_impact(stamp: Stamp, project: Any) -> Any:
    return _pick("specproof.schedule.impact", "schedule_impact")(stamp, project)
