"""Deterministic comparators: the code that decides (ARCHITECTURE §4.3-4.5).

Public API:
    class Comparison(BaseModel): verdict, rule, flags, factors ({"unit": u, "condition": k}),
        decided (False only for Op.QUALITATIVE: the judge decides).
    compare(req, attr, *, condition_sensitive=False) -> Comparison
        One requirement against one verified ProductAttribute, for every Op.
    best(req, attrs, *, condition_sensitive=False, variant=None)
        -> tuple[ProductAttribute | None, Comparison | None]
        Pick the attribute that decides. `variant` is the resolved variant (if any);
        attributes for other variant labels are ignored when one matches. Different
        variants that disagree with no resolved variant -> needs_review + variant_ambiguous.
    norm_text(text) -> str      lower-case alphanumeric tokens (letter/digit runs split)

Flags used: typical_value, condition_mismatch, kind_mismatch, variant_ambiguous,
up_to_value, range_value, no_value, no_target, no_allowed_values, partial_match,
negated, optional_feature, conflicting_evidence, no_unit, unit_from_context.
"""

from __future__ import annotations

import math
import re

from pydantic import BaseModel, Field

from specproof.check.units import normalize, normalize_voltage_system, same_kind
from specproof.contracts import (
    Condition,
    Op,
    ProductAttribute,
    Qualifier,
    Quantity,
    QuantityKind,
    Requirement,
    Verdict,
)

_NUMERIC_OPS = {Op.GE, Op.GT, Op.LE, Op.LT, Op.EQ, Op.BETWEEN, Op.SUPPORTS}
_LIMIT_OPS = {Op.GE, Op.GT, Op.LE, Op.LT, Op.BETWEEN}  # guaranteed min/max
_SYM = {Op.GE: "≥", Op.GT: ">", Op.LE: "≤", Op.LT: "<", Op.EQ: "="}
_NEG_RE = re.compile(
    r"\bnot\s+(?:available|included|provided|supplied|offered|furnished)\b|\bexcluded\b|"
    r"^\s*(?:no|none|n/?a|false)\s*\.?\s*$",
    re.I,
)
_OPTIONAL_RE = re.compile(r"\boption(?:al)?\b", re.I)
_EPS = 1e-9


class Comparison(BaseModel):
    """Outcome of one deterministic comparison."""

    verdict: Verdict
    rule: str = Field(description="The rule applied, in plain words.")
    flags: list[str] = Field(default_factory=list)
    factors: dict[str, float] = Field(default_factory=dict)
    decided: bool = True


def norm_text(text: str) -> str:
    """Lower-case, alphanumeric tokens separated by single spaces; 'UL1558' -> 'ul 1558'."""
    t = re.sub(r"[^a-z0-9.]+", " ", text.lower())
    t = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", t)
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _contains(hay: str, needle: str) -> bool:
    n = norm_text(needle)
    return bool(n) and f" {n} " in f" {norm_text(hay)} "


def _nr(rule: str, *flags: str, factors: dict[str, float] | None = None) -> Comparison:
    return Comparison(
        verdict=Verdict.NEEDS_REVIEW, rule=rule, flags=list(flags), factors=factors or {}
    )


# ---------------------------------------------------------------------------
# Conditions
# ---------------------------------------------------------------------------


def _cond_ok(req_c: Condition, attr_c: Condition) -> bool:
    if req_c.value is None:
        return _contains(attr_c.text, req_c.text) or _contains(req_c.text, attr_c.text)
    if attr_c.value is None:
        return False
    lo = attr_c.value
    hi = attr_c.value_max if attr_c.value_max is not None else attr_c.value
    if req_c.op == "eq":
        return math.isclose(lo, req_c.value, rel_tol=1e-6) and math.isclose(
            hi, req_c.value, rel_tol=1e-6
        )
    if req_c.op == "ge":
        return lo >= req_c.value - _EPS
    if req_c.op == "le":
        return hi <= req_c.value + _EPS
    r_hi = req_c.value_max if req_c.value_max is not None else req_c.value
    return lo >= req_c.value - _EPS and hi <= r_hi + _EPS


def _condition_factor(
    req: Requirement, attr: ProductAttribute, condition_sensitive: bool
) -> tuple[float | None, list[str]]:
    """(k, unmatched condition texts). k None means a mismatch (forces needs_review)."""
    if not req.conditions:
        return (0.80 if condition_sensitive and not attr.conditions else 1.0), []
    bad: list[str] = []
    for rc in req.conditions:
        hits = [ac for ac in attr.conditions if ac.key == rc.key]
        if not hits or not any(_cond_ok(rc, ac) for ac in hits):
            bad.append(rc.text)
    return (None if bad else 1.0), bad


# ---------------------------------------------------------------------------
# Numeric
# ---------------------------------------------------------------------------


_UNITLESS_KINDS = {QuantityKind.COUNT, QuantityKind.RATIO}


def _unit_factor(q: Quantity, quote: str, target: Quantity) -> tuple[float, list[str]]:
    if not q.unit:
        # A count or a per-unit ratio (power factor) is legitimately unitless when the
        # requirement itself states no unit; only then is a missing unit not a doubt.
        if not target.unit and target.kind in _UNITLESS_KINDS:
            return 1.0, []
        return 0.60, ["no_unit"]
    if q.unit in q.text or q.unit in quote:
        return 1.0, []
    return 0.85, ["unit_from_context"]


def _bounds(q: Quantity) -> tuple[float | None, float | None]:
    lo = q.norm_value if q.norm_value is not None else q.value
    hi = q.norm_value_max if q.norm_value_max is not None else q.value_max
    return lo, hi


def _numeric(req: Requirement, attr: ProductAttribute, k: float) -> Comparison:
    if req.target is None or req.target.value is None:
        return _nr(f"{req.op.value}: requirement has no numeric target", "no_target")
    target = normalize(req.target)
    prov = normalize(attr.value)
    if prov.value is None:
        return _nr(f"{req.op.value}: no numeric value provided", "no_value")
    u, uflags = _unit_factor(prov, attr.source.quote, target)
    factors = {"unit": u, "condition": k}
    allow_heat = "heat" in req.parameter
    if target.unit and prov.unit and not same_kind(target, prov, allow_heat=allow_heat):
        return _nr(
            f"kind mismatch: provided {prov.text} ({prov.kind.value}) vs required "
            f"{target.text} ({target.kind.value}); not converted",
            "kind_mismatch",
            factors=factors,
        )
    if not prov.unit and target.unit:
        # unit not printed: read the provided number in the requirement's unit
        prov = normalize(prov.model_copy(update={"unit": target.unit}))
    elif prov.unit and not target.unit:
        target = normalize(target.model_copy(update={"unit": prov.unit}))
        factors["unit"] = min(u, 0.85)
    p_lo, p_hi = _bounds(prov)
    t_lo, t_hi = _bounds(target)
    assert p_lo is not None and t_lo is not None
    op, qual = req.op, prov.qualifier
    ptxt, ttxt = prov.text.strip(), target.text.strip()
    flags = list(uflags)

    if qual in (Qualifier.TYPICAL, Qualifier.NOMINAL) and op in _LIMIT_OPS:
        return _nr(
            f"provided {ptxt} is a {qual.value} value; it cannot satisfy a guaranteed limit "
            f"({_SYM.get(op, op.value)} {ttxt})",
            "typical_value",
            *flags,
            factors=factors,
        )

    if op == Op.SUPPORTS:
        lo = -math.inf if qual == Qualifier.UP_TO else p_lo
        hi = p_hi if p_hi is not None else (p_lo if qual != Qualifier.MIN else math.inf)
        need_hi = t_hi if t_hi is not None else t_lo
        ok = lo - _EPS <= t_lo and need_hi <= hi + _EPS
        return Comparison(
            verdict=Verdict.COMPLIES if ok else Verdict.DEVIATES,
            rule=f"provided capability {ptxt} {'covers' if ok else 'does not cover'} "
            f"required {ttxt}",
            flags=flags,
            factors=factors,
        )

    if qual == Qualifier.UP_TO and op in (Op.GE, Op.GT, Op.EQ):
        return _nr(
            f"provided '{ptxt}' is a capability maximum; it satisfies a "
            f"{_SYM.get(op, op.value)} requirement only as supports",
            "up_to_value",
            *flags,
            factors=factors,
        )
    if p_hi is not None and op == Op.EQ:
        return _nr(f"provided range {ptxt} vs exact {ttxt}", "range_value", *flags, factors=factors)

    if op == Op.BETWEEN:
        r_hi = t_hi if t_hi is not None else t_lo
        hi = p_hi if p_hi is not None else p_lo
        ok = t_lo - _EPS <= p_lo and hi <= r_hi + _EPS
        rule = f"provided {ptxt} {'within' if ok else 'outside'} required {ttxt}"
    else:
        # ranges: the guaranteed end is the one that matters
        val = p_hi if (p_hi is not None and op in (Op.LE, Op.LT)) else p_lo
        if op == Op.GE:
            ok = val >= t_lo - _EPS * max(1.0, abs(t_lo))
        elif op == Op.GT:
            ok = val > t_lo
        elif op == Op.LE:
            ok = val <= t_lo + _EPS * max(1.0, abs(t_lo))
        elif op == Op.LT:
            ok = val < t_lo
        else:
            ok = math.isclose(val, t_lo, rel_tol=1e-9, abs_tol=1e-9)
        sym = _SYM[op] if ok else {"≥": "<", ">": "≤", "≤": ">", "<": "≥", "=": "≠"}[_SYM[op]]
        rule = f"provided {ptxt} {sym} required {ttxt}"
    return Comparison(
        verdict=Verdict.COMPLIES if ok else Verdict.DEVIATES,
        rule=rule,
        flags=flags,
        factors=factors,
    )


# ---------------------------------------------------------------------------
# Text ops
# ---------------------------------------------------------------------------


def _one_of(req: Requirement, attr: ProductAttribute, k: float) -> Comparison:
    if not req.allowed_values:
        return _nr("one_of: requirement lists no allowed values", "no_allowed_values")
    ptxt = attr.value.text
    factors = {"unit": 1.0, "condition": k}
    p_sys = normalize_voltage_system(ptxt)
    for allowed in req.allowed_values:
        a_sys = normalize_voltage_system(allowed)
        if p_sys and a_sys and p_sys == a_sys:
            return Comparison(
                verdict=Verdict.COMPLIES,
                rule=f"provided '{ptxt}' = allowed '{allowed}' (voltage system {p_sys})",
                factors=factors,
            )
        if norm_text(ptxt) == norm_text(allowed):
            return Comparison(
                verdict=Verdict.COMPLIES,
                rule=f"provided '{ptxt}' = allowed '{allowed}'",
                factors=factors,
            )
    hits = [a for a in req.allowed_values if _contains(ptxt, a)]
    if hits:
        return Comparison(
            verdict=Verdict.COMPLIES,
            rule=f"provided '{ptxt}' states allowed '{hits[0]}'",
            factors={"unit": 0.85, "condition": k},
        )
    allowed_s = ", ".join(f"'{a}'" for a in req.allowed_values)
    return Comparison(
        verdict=Verdict.DEVIATES,
        rule=f"provided '{ptxt}' is not one of {allowed_s}",
        factors=factors,
    )


def _contains_all_text(req: Requirement, text: str, k: float) -> Comparison:
    if not req.allowed_values:
        return _nr("contains_all: requirement lists no required values", "no_allowed_values")
    missing = [a for a in req.allowed_values if not _contains(text, a)]
    factors = {"unit": 1.0, "condition": k}
    if not missing:
        return Comparison(
            verdict=Verdict.COMPLIES,
            rule="provided states every required value: " + ", ".join(req.allowed_values),
            factors=factors,
        )
    # The document states its own list (e.g. its listings) and a required item is not in it:
    # a deviation by the labeling rules (docs/DATASET.md, wrong_standard). Absence of any list
    # goes through the missing logic instead, never here.
    return Comparison(
        verdict=Verdict.DEVIATES,
        rule="provided list does not include: " + ", ".join(missing),
        flags=["partial_match"],
        factors=factors,
    )


def _exists(req: Requirement, attr: ProductAttribute, k: float) -> Comparison:
    text = f"{attr.value.text}"
    factors = {"unit": 1.0, "condition": k}
    if _OPTIONAL_RE.search(text):
        return _nr(f"provided '{text}' marks it optional", "optional_feature", factors=factors)
    if _NEG_RE.search(text):
        return Comparison(
            verdict=Verdict.DEVIATES,
            rule=f"provided '{text}' states it is not furnished",
            flags=["negated"],
            factors=factors,
        )
    return Comparison(
        verdict=Verdict.COMPLIES,
        rule=f"verified affirmative evidence: '{text}'",
        factors=factors,
    )


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------


def compare(
    req: Requirement, attr: ProductAttribute, *, condition_sensitive: bool = False
) -> Comparison:
    """Compare one requirement with one verified attribute."""
    if req.op == Op.QUALITATIVE:
        return Comparison(
            verdict=Verdict.NEEDS_REVIEW,
            rule="qualitative: decided by a 3-vote judge",
            decided=False,
        )
    k, bad = _condition_factor(req, attr, condition_sensitive)
    if k is None:
        stated = "; ".join(c.text for c in attr.conditions) or "no condition"
        return _nr(
            f"required condition(s) {'; '.join(bad)} not matched by provided ({stated})",
            "condition_mismatch",
        )
    if req.op in _NUMERIC_OPS:
        return _numeric(req, attr, k)
    if req.op == Op.ONE_OF:
        return _one_of(req, attr, k)
    if req.op == Op.CONTAINS_ALL:
        return _contains_all_text(req, attr.value.text, k)
    return _exists(req, attr, k)


def _variant_match(label: str | None, variant: str | None) -> bool:
    if not label or not variant:
        return False
    a, b = norm_text(label), norm_text(variant)
    return bool(a and b) and (a == b or f" {a} " in f" {b} " or f" {b} " in f" {a} ")


def best(
    req: Requirement,
    attrs: list[ProductAttribute],
    *,
    condition_sensitive: bool = False,
    variant: str | None = None,
) -> tuple[ProductAttribute | None, Comparison | None]:
    """Choose the attribute that decides the requirement, with its comparison."""
    if not attrs:
        return None, None
    pool = attrs
    if variant:
        matching = [a for a in attrs if _variant_match(a.variant_label, variant)]
        if matching:
            pool = matching + [a for a in attrs if not a.variant_label]
    results = [(a, compare(req, a, condition_sensitive=condition_sensitive)) for a in pool]

    if req.op == Op.CONTAINS_ALL and not any(c.verdict == Verdict.COMPLIES for _, c in results):
        union = " ; ".join(a.value.text for a in pool)
        k_vals = [c.factors.get("condition", 1.0) for _, c in results if c.factors]
        comb = _contains_all_text(req, union, min(k_vals) if k_vals else 1.0)
        if comb.verdict == Verdict.COMPLIES:
            comb.flags.append("multi_evidence")
            return pool[0], comb

    decided = [(a, c) for a, c in results if c.verdict in (Verdict.COMPLIES, Verdict.DEVIATES)]
    if not decided:
        return results[0]
    verdicts = {c.verdict for _, c in decided}
    if len(verdicts) > 1:
        labels = {norm_text(a.variant_label) for a, _ in decided if a.variant_label}
        a0, c0 = decided[0]
        flag = "variant_ambiguous" if len(labels) > 1 else "conflicting_evidence"
        rules = " | ".join(f"{a.variant_label or 'unlabeled'}: {c.rule}" for a, c in decided)
        return a0, _nr(f"evidence disagrees ({rules})", flag, *c0.flags, factors=c0.factors)

    def score(item: tuple[ProductAttribute, Comparison]) -> float:
        a, c = item
        s = a.source.match_score / 100.0
        for v in c.factors.values():
            s *= v
        return s + (1.0 if _variant_match(a.variant_label, variant) else 0.0)

    return max(decided, key=score)
