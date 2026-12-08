"""Turn verified evidence, judge votes or a missing scan into one `Finding` per requirement.

Confidence follows ARCHITECTURE §4.7 (factors kept in `confidence_factors`); a security flag
on an evidence page halves it and adds `injection_nearby`; then the abstention threshold τ
turns low-confidence verdicts into `needs_review`, keeping the lean in the flags/rationale.
"""

from __future__ import annotations

from dataclasses import dataclass

from specproof.check import _compat
from specproof.check.context import DocContext
from specproof.check.judge import JudgeResult
from specproof.check.verify import Verified
from specproof.contracts import (
    DecidedBy,
    Finding,
    Op,
    ProductAttribute,
    Requirement,
    SourceRef,
    VariantContext,
    Verdict,
)
from specproof.contracts.ids import stable_id
from specproof.ingest.normalize import normalize_text

SPEC_AMBIGUITY = frozenset({"unresolved_bracket", "conflicting"})
UNIT_FACTOR = {"explicit": 1.0, "header": 0.85, "none": 0.6}
INJECTION_FACTOR = 0.5
TEXT_OPS = frozenset({Op.ONE_OF, Op.CONTAINS_ALL, Op.EXISTS, Op.IS_TRUE})  # no unit involved


@dataclass
class Decision:
    verdict: Verdict
    decided_by: DecidedBy
    confidence: float
    factors: dict[str, float]
    flags: list[str]
    rule: str | None
    rationale: str
    provided: list[ProductAttribute]
    evidence: list[SourceRef]


def _same_variant(label: str | None, variant: str) -> bool:
    if label is None:
        return True
    a, b = normalize_text(label), normalize_text(variant)
    return a == b or a in b or b in a


def usable(items: list[Verified], variant: VariantContext) -> list[Verified]:
    """Attributes that belong to the checked variant (unlabelled values apply to all)."""
    if variant.resolved_variant is None:
        return items
    return [v for v in items if _same_variant(v.attr.variant_label, variant.resolved_variant)]


def _variant_factor(variant: VariantContext) -> float:
    """v = 1.0: the variant is single, from input or a quoted cover sheet/BOM, or every variant
    agrees (ambiguous cases never reach here). No heuristic resolution exists yet (v = 0.6)."""
    return 1.0


def _security(
    evidence: list[SourceRef],
    ctx: DocContext,
    c: float,
    factors: dict[str, float],
    flags: list[str],
) -> float:
    flagged = ctx.flagged_pages()
    if any(s.page in flagged for s in evidence if s.page is not None):
        factors["security"] = INJECTION_FACTOR
        if "injection_nearby" not in flags:
            flags.append("injection_nearby")
        return c * INJECTION_FACTOR
    return c


def decide_rule(
    req: Requirement, items: list[Verified], ctx: DocContext, variant: VariantContext
) -> Decision:
    """Deterministic comparison over the verified attributes of one requirement."""
    entry = ctx.vocab.get(req.parameter)
    cs = bool(entry and entry.condition_sensitive)
    flags: list[str] = []
    labels = {v.attr.variant_label for v in items if v.attr.variant_label}
    if variant.resolved_variant is None and len(labels) > 1:
        # Unresolved variant: decide only where every variant agrees (§4.5).
        groups: dict[str, list[Verified]] = {}
        for v in items:
            groups.setdefault(v.attr.variant_label or "", []).append(v)
        outcomes = []
        for g in groups.values():
            _attr, cmp = _compat.best(req, [v.attr for v in g], condition_sensitive=cs)
            outcomes.append(cmp.verdict if cmp else Verdict.NEEDS_REVIEW)
        if len(set(outcomes)) > 1:
            return Decision(
                Verdict.NEEDS_REVIEW,
                DecidedBy.NONE,
                0.5,
                {"v": 0.0},
                ["variant_ambiguous"],
                None,
                "The document lists several variants that give different results and the "
                "proposed variant is not identified.",
                [v.attr for v in items],
                [v.attr.source for v in items],
            )
        flags.append("variants_agree")
    attrs = [v.attr for v in items]
    attr, cmp = _compat.best(req, attrs, condition_sensitive=cs)
    if attr is None or cmp is None:
        return Decision(
            Verdict.NEEDS_REVIEW, DecidedBy.NONE, 0.5, {}, ["no_comparison"], None,
            "Evidence was found but could not be compared.", attrs, [a.source for a in attrs],
        )  # fmt: skip
    chosen = next(v for v in items if v.attr is attr)
    flags += [f for f in cmp.flags if f not in flags]
    c, factors = _compat.rule_confidence(
        attr.source.match_score,
        {**cmp.factors, "u": 1.0 if req.op in TEXT_OPS else UNIT_FACTOR[chosen.unit_source]},
        variant_factor=_variant_factor(variant),
    )
    evidence = [attr.source] + [a.source for a in attrs if a is not attr]
    c = _security([attr.source], ctx, c, factors, flags)
    verdict = cmp.verdict
    decided = DecidedBy.RULE if verdict != Verdict.NEEDS_REVIEW else DecidedBy.NONE
    rationale = cmp.rule or f"Compared {req.parameter} by rule."
    return Decision(
        verdict,
        decided,
        c,
        factors,
        flags,
        cmp.rule,
        rationale,
        [attr] + [a for a in attrs if a is not attr],
        evidence,
    )


def decide_judge(req: Requirement, jr: JudgeResult, ctx: DocContext) -> Decision:
    """3-vote majority; confidence 0.90 x agreement x q."""
    votes = ", ".join(f"{v.prompt.removeprefix('judge_')}={v.verdict.value}" for v in jr.votes)
    q = _compat.quote_factor(jr.best_match_score) if jr.evidence else 1.0
    c, factors = _compat.judge_confidence(jr.agreement, q)
    flags: list[str] = []
    c = _security(jr.evidence, ctx, c, factors, flags)
    verdict = jr.verdict
    rationale = f"Model vote ({votes}); majority {verdict.value}."
    return Decision(
        verdict,
        DecidedBy.LLM if verdict != Verdict.NEEDS_REVIEW else DecidedBy.NONE,
        c,
        factors,
        flags,
        None,
        rationale,
        [],
        jr.evidence,
    )


def decide_missing(req: Requirement, coverage: float, salience: float) -> Decision:
    c, factors = _compat.missing_confidence(coverage, salience)
    return Decision(
        Verdict.MISSING,
        DecidedBy.RULE,
        c,
        factors,
        [],
        "retrieval and full-document term scan found nothing",
        f"The submittal does not state {req.parameter.replace('_', ' ')}: retrieval and a "
        "full-document scan for its terms found nothing.",
        [],
        [],
    )


def decide_unproven(req: Requirement, pages: list[int], rejected: int) -> Decision:
    where = ", ".join(str(p) for p in pages[:5])
    return Decision(
        Verdict.NEEDS_REVIEW,
        DecidedBy.NONE,
        0.5,
        {},
        ["evidence_unverified"],
        None,
        f"Related text appears on page(s) {where}, but no value could be verified "
        f"({rejected} draft(s) failed verification). A person should check.",
        [],
        [],
    )


def not_applicable(req: Requirement) -> Decision:
    return Decision(
        Verdict.NOT_APPLICABLE,
        DecidedBy.NONE,
        1.0,
        {},
        [],
        None,
        "Not checkable from product data (e.g. field test, site work or drawings).",
        [],
        [],
    )


def finalize(req: Requirement, d: Decision, report_id: str, tau: float) -> Finding:
    """Spec ambiguity and the abstention threshold, then the `Finding`."""
    verdict, flags = d.verdict, list(d.flags)
    rationale = d.rationale
    if verdict in (Verdict.COMPLIES, Verdict.DEVIATES, Verdict.MISSING):
        amb = sorted(SPEC_AMBIGUITY & set(req.ambiguity))
        if amb:
            flags += ["spec_ambiguous", f"lean:{verdict.value}"]
            rationale += f" The spec text is ambiguous ({', '.join(amb)}); a person must decide."
            verdict = Verdict.NEEDS_REVIEW
        else:
            new_verdict, flags = _compat.apply_threshold(verdict, d.confidence, tau, flags)
            if new_verdict != verdict:
                rationale += (
                    f" Confidence {d.confidence:.2f} is below the threshold {tau:.2f}; "
                    f"leaning {verdict.value}."
                )
            verdict = new_verdict
    decided_by = d.decided_by if verdict not in (Verdict.NEEDS_REVIEW,) else DecidedBy.NONE
    if verdict == Verdict.NOT_APPLICABLE:
        decided_by = DecidedBy.NONE
    return Finding(
        finding_id=stable_id("fnd", report_id, req.req_id),
        req_id=req.req_id,
        parameter=req.parameter,
        verdict=verdict,
        severity=req.severity,
        decided_by=decided_by,
        confidence=round(max(0.0, min(1.0, d.confidence)), 4),
        confidence_factors={k: round(v, 4) for k, v in d.factors.items()},
        required_text=req.text,
        required=req.target,
        provided=d.provided,
        spec_ref=req.source,
        evidence_refs=d.evidence,
        rule=d.rule,
        rationale=rationale,
        flags=flags,
    )
