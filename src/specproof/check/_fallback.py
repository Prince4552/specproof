"""Minimal stand-ins for Lane B1's core-rule modules, used only while those modules are absent.

`_compat` prefers `check.units`, `check.compare`, `check.confidence`, `check.stamp` and
`schedule.impact`; these fallbacks keep the pipeline runnable and testable without them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

import yaml

from specproof.contracts import (
    Finding,
    Op,
    ProductAttribute,
    ProjectContext,
    Qualifier,
    Quantity,
    QuantityKind,
    Requirement,
    ReviewerComment,
    ScheduleImpact,
    Severity,
    Stamp,
    Verdict,
)
from specproof.contracts.ids import stable_id
from specproof.vocab import CONFIG_DIR, load_severity

K = QuantityKind
_UNITS: dict[str, tuple[QuantityKind, float]] = {
    "v": (K.VOLTAGE, 1), "kv": (K.VOLTAGE, 1e3),
    "a": (K.CURRENT, 1), "ka": (K.CURRENT, 1e3),
    "w": (K.REAL_POWER, 1), "kw": (K.REAL_POWER, 1e3), "mw": (K.REAL_POWER, 1e6),
    "va": (K.APPARENT_POWER, 1), "kva": (K.APPARENT_POWER, 1e3), "mva": (K.APPARENT_POWER, 1e6),
    "var": (K.REACTIVE_POWER, 1), "kvar": (K.REACTIVE_POWER, 1e3),
    "hz": (K.FREQUENCY, 1), "%": (K.RATIO, 1), "percent": (K.RATIO, 1),
    "dba": (K.SOUND_LEVEL, 1), "db(a)": (K.SOUND_LEVEL, 1),
    "s": (K.TIME, 1), "sec": (K.TIME, 1), "min": (K.TIME, 60), "minutes": (K.TIME, 60),
    "h": (K.TIME, 3600), "c": (K.TEMPERATURE, 1), "°c": (K.TEMPERATURE, 1),
    "m": (K.LENGTH, 1), "mm": (K.LENGTH, 1e-3), "kg": (K.MASS, 1),
}  # fmt: skip


def to_quantity(
    *,
    text: str,
    value: float | None,
    value_max: float | None,
    unit: str | None,
    qualifier: Qualifier,
) -> Quantity:
    u = (unit or "").strip().lower().replace(" ", "")
    kind, factor = _UNITS.get(u, (K.OTHER, 1.0))
    known = u in _UNITS
    return Quantity(
        text=text,
        value=value,
        value_max=value_max,
        unit=unit,
        norm_value=value * factor if known and value is not None else None,
        norm_value_max=value_max * factor if known and value_max is not None else None,
        norm_unit=u if known else None,
        kind=kind if known else (K.TEXT if value is None else K.OTHER),
        qualifier=qualifier,
    )


@dataclass
class Comparison:
    verdict: Verdict
    rule: str
    flags: list[str] = field(default_factory=list)
    factors: dict[str, float] = field(default_factory=dict)
    decided: bool = True


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower().replace("volts", "").replace("v", ""))


def _review(rule: str, flag: str) -> Comparison:
    return Comparison(Verdict.NEEDS_REVIEW, rule, [flag], {}, False)


def compare(
    req: Requirement, attr: ProductAttribute, *, condition_sensitive: bool = False
) -> Comparison:
    q = attr.value
    if req.op in (Op.EXISTS, Op.IS_TRUE):
        return Comparison(Verdict.COMPLIES, "exists: verified affirmative statement")
    if req.op == Op.ONE_OF:
        ok = any(_norm(a) and _norm(a) in _norm(q.text) for a in req.allowed_values)
        return Comparison(
            Verdict.COMPLIES if ok else Verdict.DEVIATES, f"one_of {req.allowed_values}"
        )
    if req.op == Op.CONTAINS_ALL:
        miss = [a for a in req.allowed_values if _norm(a) not in _norm(q.text)]
        if miss:
            return _review(f"contains_all: not shown {miss}", "partial_listing")
        return Comparison(Verdict.COMPLIES, "contains_all")
    t = req.target
    if t is None or t.value is None:
        return _review("no numeric target", "no_target")
    tq = to_quantity(
        text=t.text, value=t.value, value_max=t.value_max, unit=t.unit, qualifier=t.qualifier
    )
    if q.norm_value is None or tq.norm_value is None:
        return _review("value or unit missing", "unit_missing")
    if q.kind != tq.kind:
        return _review(f"kind {q.kind.value} vs required {tq.kind.value}", "kind_mismatch")
    if req.op in (Op.GE, Op.GT, Op.LE, Op.LT) and q.qualifier in (
        Qualifier.TYPICAL,
        Qualifier.NOMINAL,
    ):
        return _review("typical/nominal value cannot prove a guaranteed limit", "typical_value")
    factors: dict[str, float] = {}
    for c in req.conditions:
        if not any(a.key == c.key and a.value == c.value for a in attr.conditions):
            return _review(f"condition {c.text} not matched", "condition_mismatch")
    if not req.conditions and condition_sensitive and not attr.conditions:
        factors["k"] = 0.8
    v, tv = q.norm_value, tq.norm_value
    ops: dict[Op, bool] = {
        Op.GE: v >= tv, Op.GT: v > tv, Op.LE: v <= tv, Op.LT: v < tv, Op.EQ: v == tv,
        Op.BETWEEN: tq.norm_value_max is not None and tv <= v <= tq.norm_value_max,
        Op.SUPPORTS: (q.norm_value_max or v) >= tv and v <= tv,
    }  # fmt: skip
    got = ops.get(req.op)
    if got is None:
        return _review(f"op {req.op.value} not supported", "unsupported_op")
    ok = bool(got)
    rule = f"{q.text} {'meets' if ok else 'fails'} {req.op.value} {t.text}"
    return Comparison(Verdict.COMPLIES if ok else Verdict.DEVIATES, rule, [], factors)


def best(
    req: Requirement, attrs: list[ProductAttribute], *, condition_sensitive: bool = False
) -> tuple[ProductAttribute | None, Comparison | None]:
    scored = [(a, compare(req, a, condition_sensitive=condition_sensitive)) for a in attrs]
    if not scored:
        return None, None
    scored.sort(key=lambda ac: (not ac[1].decided, -ac[0].source.match_score))
    return scored[0]


def quote_factor(score: float) -> float:
    return 1.0 if score >= 100 else 0.95 if score >= 97 else 0.85


def rule_confidence(
    match_score: float, factors: dict[str, float], variant_factor: float = 1.0
) -> tuple[float, dict[str, float]]:
    f = {"q": quote_factor(match_score), **factors, "v": variant_factor}
    c = 0.99
    for v in f.values():
        c *= v
    return c, f


def judge_confidence(agreement: float, q: float) -> tuple[float, dict[str, float]]:
    return 0.9 * agreement * q, {"agreement": agreement, "q": q}


def missing_confidence(text_coverage: float, salience: float) -> tuple[float, dict[str, float]]:
    return 0.9 * text_coverage * salience, {"text_coverage": text_coverage, "salience": salience}


def apply_threshold(
    verdict: Verdict, confidence: float, tau: float, flags: list[str]
) -> tuple[Verdict, list[str]]:
    if confidence < tau and verdict in (Verdict.COMPLIES, Verdict.DEVIATES, Verdict.MISSING):
        return Verdict.NEEDS_REVIEW, [*flags, "low_confidence", f"lean:{verdict.value}"]
    return verdict, flags


def load_tau(path: Path = CONFIG_DIR / "calibration.yaml") -> float:
    return float((yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("tau", 0.8))


def stamp_for(
    findings: list[Finding], requirements: list[Requirement]
) -> tuple[Stamp, bool, float]:
    sev = load_severity()
    dev = [f for f in findings if f.verdict == Verdict.DEVIATES]
    miss = [f for f in findings if f.verdict == Verdict.MISSING]
    if any(sev.is_fundamental(f.parameter) for f in dev):
        stamp, drivers = Stamp.D, [f for f in dev if sev.is_fundamental(f.parameter)]
    elif [f for f in dev if f.severity != Severity.MINOR] or [
        f for f in miss if f.severity == Severity.CRITICAL
    ]:
        drivers = [f for f in dev + miss if f.severity != Severity.MINOR]
        stamp = Stamp.C
    elif dev or miss:
        stamp, drivers = Stamp.B, dev + miss
    else:
        stamp, drivers = Stamp.A, findings
    provisional = any(
        f.severity == Severity.CRITICAL and f.verdict == Verdict.NEEDS_REVIEW for f in findings
    )
    conf = min((f.confidence for f in drivers), default=1.0)
    return stamp, provisional, conf


def comments_for(findings: list[Finding], requirements: list[Requirement]) -> list[ReviewerComment]:
    out = []
    for f in findings:
        if f.verdict not in (Verdict.DEVIATES, Verdict.MISSING, Verdict.NEEDS_REVIEW):
            continue
        what = {
            "deviates": "does not meet",
            "missing": "does not show",
            "needs_review": "needs review for",
        }
        text = (
            f"Paragraph {f.spec_ref.paragraph_id}: submittal {what[f.verdict.value]} "
            f"the requirement: {f.required_text}"
        )
        out.append(
            ReviewerComment(
                comment_id=stable_id("cmt", f.finding_id),
                req_id=f.req_id,
                severity=f.severity,
                text=text,
                spec_ref=f.spec_ref,
                evidence_ref=f.evidence_refs[0] if f.evidence_refs else None,
            )
        )
    return out


def schedule_impact(stamp: Stamp, project: ProjectContext) -> ScheduleImpact:
    cycles = 1 if stamp in (Stamp.C, Stamp.D) else 0
    a = [f"stamp {stamp.value}: {cycles} resubmittal cycle(s)"]
    approval = delivery = None
    if project.submittal_date:
        approval = project.submittal_date + timedelta(
            days=project.review_cycle_days
            + cycles * (project.resubmittal_prep_days + project.review_cycle_days)
        )
        if project.quoted_lead_time_weeks is not None:
            delivery = approval + timedelta(
                days=round(project.quoted_lead_time_weeks * 7) + project.shipping_days
            )
    fl = (
        (project.need_on_site_date - delivery).days
        if delivery and project.need_on_site_date
        else None
    )
    misses = approval > project.order_by_date if approval and project.order_by_date else None
    return ScheduleImpact(
        expected_resubmittal_cycles=cycles,
        projected_approval_date=approval,
        projected_delivery_date=delivery,
        float_days=fl,
        misses_order_by=misses,
        at_risk=bool((fl is not None and fl < 0) or misses),
        assumptions=a,
    )
