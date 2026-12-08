"""Stamp recommendation and reviewer comments (ARCHITECTURE §4.9).

Public API:
    stamp_for(findings, requirements) -> tuple[Stamp, bool, float]
        (stamp, stamp_provisional, stamp_confidence).
        D: a fundamental parameter (severity.yaml `fundamental`) deviates.
        C: any critical or major deviation, or any critical missing.
        B: only minor deviations or missing items.
        A: nothing deviates or is missing (needs_review does not move the stamp but a
           critical needs_review makes it provisional).
        A deviation on a non-mandatory ("should") requirement counts as minor.
        stamp_confidence = lowest confidence among the findings that drive the stamp
        (all findings for A; 1.0 when there are none).
    comments_for(findings, requirements) -> list[ReviewerComment]
        One deterministic comment per deviates / missing / needs_review finding, most severe
        first; cites spec paragraph and page and the submittal page. Uses only text already
        in the finding (required_text, verified quotes, rule): no new facts.
    severity_rank(sev) -> int
"""

from __future__ import annotations

from specproof.contracts import (
    Finding,
    Requirement,
    ReviewerComment,
    Severity,
    SourceRef,
    Stamp,
    Verdict,
)
from specproof.contracts.ids import stable_id
from specproof.vocab import load_severity

_RANK = {Severity.CRITICAL: 0, Severity.MAJOR: 1, Severity.MINOR: 2}
_BAD = (Verdict.DEVIATES, Verdict.MISSING)


def severity_rank(sev: Severity) -> int:
    """0 critical, 1 major, 2 minor."""
    return _RANK[sev]


def _effective_severity(f: Finding, reqs: dict[str, Requirement]) -> Severity:
    req = reqs.get(f.req_id)
    if req is not None and not req.mandatory:
        return Severity.MINOR
    return f.severity


def stamp_for(
    findings: list[Finding], requirements: list[Requirement]
) -> tuple[Stamp, bool, float]:
    """Recommended stamp, whether it is provisional, and its confidence."""
    reqs = {r.req_id: r for r in requirements}
    rules = load_severity()
    provisional = any(
        f.verdict == Verdict.NEEDS_REVIEW and f.severity == Severity.CRITICAL for f in findings
    )
    dev = [f for f in findings if f.verdict == Verdict.DEVIATES]
    d_drivers = [
        f
        for f in dev
        if rules.is_fundamental(f.parameter) and _effective_severity(f, reqs) != Severity.MINOR
    ]
    if d_drivers:
        return Stamp.D, provisional, _min_conf(d_drivers)
    c_drivers = [
        f
        for f in findings
        if (
            f.verdict == Verdict.DEVIATES
            and _effective_severity(f, reqs) in (Severity.CRITICAL, Severity.MAJOR)
        )
        or (f.verdict == Verdict.MISSING and _effective_severity(f, reqs) == Severity.CRITICAL)
    ]
    if c_drivers:
        return Stamp.C, provisional, _min_conf(c_drivers)
    b_drivers = [f for f in findings if f.verdict in _BAD]
    if b_drivers:
        return Stamp.B, provisional, _min_conf(b_drivers)
    # A means everything complies or is not applicable: any open item keeps it provisional.
    open_items = any(f.verdict == Verdict.NEEDS_REVIEW for f in findings)
    return Stamp.A, provisional or open_items, _min_conf(findings)


def _min_conf(fs: list[Finding]) -> float:
    return min((f.confidence for f in fs), default=1.0)


def _cite_spec(ref: SourceRef, req: Requirement | None) -> str:
    para = ref.paragraph_id or (req.paragraph_id if req else None)
    parts = []
    if para:
        parts.append(f"Para {para}")
    else:
        parts.append("The specification")
    if ref.page:
        parts.append(f"(spec p.{ref.page})")
    return " ".join(parts)


def _cite_ev(ref: SourceRef) -> str:
    return f"Submittal p.{ref.page}" if ref.page else "The submittal"


def _text(f: Finding, req: Requirement | None) -> str:
    spec = _cite_spec(f.spec_ref, req)
    required = f.required_text.strip().rstrip(".")
    ev = f.evidence_refs[0] if f.evidence_refs else None
    if f.verdict == Verdict.DEVIATES:
        where = f'{_cite_ev(ev)} states "{ev.quote}"' if ev else "The submittal evidence"
        rule = f" ({f.rule})" if f.rule else ""
        return (
            f"{spec} requires {required}. {where}{rule}. Revise to comply, or submit a "
            "deviation request for the Engineer's decision."
        )
    if f.verdict == Verdict.MISSING:
        param = f.parameter.replace("_", " ")
        return (
            f"{spec} requires {required}. The submittal does not state the {param}. "
            "Provide data demonstrating compliance."
        )
    why = ", ".join(x for x in f.flags if not x.startswith("lean:")) or "not decidable"
    where = f'{_cite_ev(ev)} states "{ev.quote}"; ' if ev else ""
    return (
        f"{spec} requires {required}. {where}compliance could not be confirmed "
        f"automatically ({why}). Reviewer to verify; vendor to clarify if needed."
    )


def comments_for(findings: list[Finding], requirements: list[Requirement]) -> list[ReviewerComment]:
    """Deterministic reviewer comments for every finding that is not clean."""
    reqs = {r.req_id: r for r in requirements}
    order = {r.req_id: i for i, r in enumerate(requirements)}
    verdict_rank = {Verdict.DEVIATES: 0, Verdict.MISSING: 1, Verdict.NEEDS_REVIEW: 2}
    open_fs = [f for f in findings if f.verdict in verdict_rank]
    open_fs.sort(
        key=lambda f: (
            verdict_rank[f.verdict],
            _RANK[f.severity],
            order.get(f.req_id, len(order)),
            f.req_id,
        )
    )
    out: list[ReviewerComment] = []
    for f in open_fs:
        req = reqs.get(f.req_id)
        out.append(
            ReviewerComment(
                comment_id=stable_id("cmt", f.finding_id, f.verdict.value),
                req_id=f.req_id,
                severity=f.severity,
                text=_text(f, req),
                spec_ref=f.spec_ref,
                evidence_ref=f.evidence_refs[0] if f.evidence_refs else None,
            )
        )
    return out
