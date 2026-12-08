"""Hand-built contract objects for the deterministic check tests (synthetic values only)."""

from __future__ import annotations

from specproof.check.units import to_quantity
from specproof.contracts import (
    Condition,
    DecidedBy,
    Finding,
    Op,
    ProductAttribute,
    Quantity,
    ReqCategory,
    Requirement,
    Severity,
    SourceRef,
    Verdict,
)

DOC = "doc_" + "a" * 16
SUB = "doc_" + "b" * 16


def spec_ref(para: str = "2.1.1", page: int = 3) -> SourceRef:
    return SourceRef(
        doc_id=DOC,
        file_name="spec.pdf",
        page=page,
        paragraph_id=para,
        quote="spec text",
        match_score=100.0,
    )


def ev_ref(quote: str, page: int = 4, score: float = 100.0) -> SourceRef:
    return SourceRef(doc_id=SUB, file_name="sub.pdf", page=page, quote=quote, match_score=score)


def req(
    parameter: str,
    op: Op,
    target: str | None = None,
    *,
    allowed: list[str] | None = None,
    conditions: list[Condition] | None = None,
    severity: Severity = Severity.CRITICAL,
    n: int = 1,
    mandatory: bool = True,
) -> Requirement:
    return Requirement(
        req_id=f"269901/2.1.1#{n}",
        spec_section="26 99 01",
        paragraph_id="2.1.1",
        text=f"{parameter} {op.value} {target or allowed}",
        category=ReqCategory.ELECTRICAL_RATING,
        parameter=parameter,
        op=op,
        target=to_quantity(target) if target else None,
        allowed_values=allowed or [],
        conditions=conditions or [],
        severity=severity,
        mandatory=mandatory,
        source=spec_ref(),
    )


def attr(
    parameter: str,
    text: str,
    *,
    quote: str | None = None,
    conditions: list[Condition] | None = None,
    variant: str | None = None,
    score: float = 100.0,
    raw: bool = False,
) -> ProductAttribute:
    value = Quantity(text=text) if raw else to_quantity(text)
    return ProductAttribute(
        parameter=parameter,
        value=value,
        conditions=conditions or [],
        variant_label=variant,
        source=ev_ref(quote or text, score=score),
        extraction_confidence=0.9,
    )


def load_cond(pct: float) -> Condition:
    return Condition(key="load_pct", value=pct, unit="%", text=f"at {pct:g}% load")


def finding(
    n: int,
    verdict: Verdict,
    *,
    parameter: str = "short_circuit_rating",
    severity: Severity = Severity.CRITICAL,
    confidence: float = 0.95,
    flags: list[str] | None = None,
    with_evidence: bool = True,
) -> Finding:
    ev = ev_ref("Short-circuit rating: 65 kA") if with_evidence else None
    return Finding(
        finding_id=f"fnd_{n:016x}",
        req_id=f"269901/2.1.1#{n}",
        parameter=parameter,
        verdict=verdict,
        severity=severity,
        decided_by=DecidedBy.RULE,
        confidence=confidence,
        required_text="at least 100 kA",
        spec_ref=spec_ref(),
        evidence_refs=[ev] if ev else [],
        rule="provided 65 kA < required 100 kA" if verdict == Verdict.DEVIATES else None,
        rationale="synthetic test finding",
        flags=flags or [],
    )
