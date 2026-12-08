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
    ProductAttribute,
    Requirement,
    SourceRef,
    VariantContext,
    Verdict,
)
from specproof.contracts.ids import stable_id
from specproof.ingest.normalize import normalize_text
from specproof.vocab import SALIENCE_FACTOR

SPEC_AMBIGUITY = frozenset({"unresolved_bracket", "conflicting"})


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
    # word-bounded: "500 kva" must not match "1500 kva", nor "syn-50" match "syn-500"
    return bool(a and b) and (a == b or f" {a} " in f" {b} " or f" {b} " in f" {a} ")


def usable(items: list[Verified], variant: VariantContext) -> list[Verified]:
    """Attributes that belong to the checked variant (unlabelled values apply to all)."""
    if variant.resolved_variant is None:
        return items
    return [v for v in items if _same_variant(v.attr.variant_label, variant.resolved_variant)]


def _variant_factor(variant: VariantContext) -> float:
    """v = 1.0: the variant is single, from input or a quoted cover sheet/BOM, or every variant
    agrees (disagreement is needs_review in `best`). No heuristic resolution exists (v = 0.6)."""
    return 1.0


def _security(
    evidence: list[SourceRef],
    ctx: DocContext,
    c: float,
    factors: dict[str, float],
    flags: list[str],
) -> tuple[float, list[str]]:
    """Security flag on an evidence page: confidence x 0.5 and `injection_nearby`."""
    flagged = ctx.flagged_pages()
    if any(s.page in flagged for s in evidence if s.page is not None):
        new_c, new_flags = _compat.security_adjust(c, flags)
        factors["security"] = new_c / c if c else 0.0
        return new_c, new_flags
    return c, flags


def decide_rule(
    req: Requirement, items: list[Verified], ctx: DocContext, variant: VariantContext
) -> Decision:
    """Deterministic comparison over the verified attributes of one requirement."""
    entry = ctx.vocab.get(req.parameter)
    cs = bool(entry and entry.condition_sensitive)
    attrs = [v.attr for v in items]
    attr, cmp = _compat.best(req, attrs, condition_sensitive=cs, variant=variant.resolved_variant)
    if attr is None or cmp is None:
        return Decision(
            Verdict.NEEDS_REVIEW, DecidedBy.NONE, 0.5, {}, ["no_comparison"], None,
            "Evidence was found but could not be compared.", attrs, [a.source for a in attrs],
        )  # fmt: skip
    flags = list(dict.fromkeys(cmp.flags))
    c, factors = _compat.rule_confidence(
        attr.source.match_score, cmp.factors, variant_factor=_variant_factor(variant)
    )
    c, flags = _security([attr.source], ctx, c, factors, flags)
    verdict = cmp.verdict
    decided = DecidedBy.RULE if verdict != Verdict.NEEDS_REVIEW else DecidedBy.NONE
    others = [a for a in attrs if a is not attr]
    return Decision(
        verdict,
        decided,
        c,
        factors,
        flags,
        cmp.rule,
        cmp.rule or f"Compared {req.parameter} by rule.",
        [attr, *others],
        [attr.source, *(a.source for a in others)],
    )


def decide_judge(req: Requirement, jr: JudgeResult, ctx: DocContext) -> Decision:
    """3-vote majority; confidence 0.90 x agreement x q."""
    votes = ", ".join(f"{v.prompt.removeprefix('judge_')}={v.verdict.value}" for v in jr.votes)
    q = _compat.quote_factor(jr.best_match_score) if jr.evidence else 1.0
    c = _compat.judge_confidence(jr.agreement, q)
    factors = {"agreement": jr.agreement, "quote": q}
    c, flags = _security(jr.evidence, ctx, c, factors, [])
    verdict = jr.verdict
    return Decision(
        verdict,
        DecidedBy.LLM if verdict != Verdict.NEEDS_REVIEW else DecidedBy.NONE,
        c,
        factors,
        flags,
        None,
        f"Model vote ({votes}); majority {verdict.value}.",
        [],
        jr.evidence,
    )


def decide_missing(req: Requirement, coverage: float, salience: str) -> Decision:
    c = _compat.missing_confidence(coverage, salience)
    return Decision(
        Verdict.MISSING,
        DecidedBy.RULE,
        c,
        {"text_coverage": coverage, "salience": SALIENCE_FACTOR.get(salience, 0.8)},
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
