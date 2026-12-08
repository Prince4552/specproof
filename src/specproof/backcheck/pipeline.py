"""BackCheck: diff a resubmittal's report against the prior review (M9b-T1).

Public API:
    backcheck(prior: ComplianceReport, current: ComplianceReport) -> BackCheckReport
        One item per requirement in the current report, by req_id:
        - new               requirement not in the prior report
        - resolved          was deviates/missing/needs_review, now complies or not_applicable
        - unresolved        was deviates/missing/needs_review, now deviates or missing
        - regressed         was complies/not_applicable, now deviates or missing
        - now_needs_review  now needs_review (and was not complying-then-failing)
        - still_ok          complies/not_applicable both times
        Regressions are listed first; the stamp is the current report's.
    status_for(prior: Verdict | None, new: Verdict) -> BackCheckStatus
Deterministic: no model calls.
"""

from __future__ import annotations

from datetime import UTC, datetime

from specproof.contracts import (
    STAMP_LABELS,
    BackCheckItem,
    BackCheckReport,
    BackCheckStatus,
    ComplianceReport,
    Finding,
    RunMeta,
    Verdict,
)
from specproof.contracts.ids import run_id, stable_id

_OK = (Verdict.COMPLIES, Verdict.NOT_APPLICABLE)
_BAD = (Verdict.DEVIATES, Verdict.MISSING)
_ORDER = [
    BackCheckStatus.REGRESSED,
    BackCheckStatus.UNRESOLVED,
    BackCheckStatus.NOW_NEEDS_REVIEW,
    BackCheckStatus.NEW,
    BackCheckStatus.RESOLVED,
    BackCheckStatus.STILL_OK,
]


def status_for(prior: Verdict | None, new: Verdict) -> BackCheckStatus:
    """Back-check status for a requirement's prior and new verdicts."""
    if prior is None:
        return BackCheckStatus.NEW
    if new in _OK:
        return BackCheckStatus.STILL_OK if prior in _OK else BackCheckStatus.RESOLVED
    if new in _BAD:
        return BackCheckStatus.REGRESSED if prior in _OK else BackCheckStatus.UNRESOLVED
    return BackCheckStatus.NOW_NEEDS_REVIEW


def _note(prior: Finding | None, new: Finding, status: BackCheckStatus) -> str:
    was = prior.verdict.value if prior else "not reviewed"
    basis = new.rule or new.rationale
    return f"{was} -> {new.verdict.value} ({status.value}). {basis}".strip()


def backcheck(prior: ComplianceReport, current: ComplianceReport) -> BackCheckReport:
    """Compare the current (resubmittal) report with the prior one, by req_id."""
    started = datetime.now(UTC)
    before = {f.req_id: f for f in prior.findings}
    items: list[BackCheckItem] = []
    for f in current.findings:
        p = before.get(f.req_id)
        status = status_for(p.verdict if p else None, f.verdict)
        items.append(
            BackCheckItem(
                req_id=f.req_id,
                parameter=f.parameter,
                prior_verdict=p.verdict if p else None,
                new_verdict=f.verdict,
                status=status,
                note=_note(p, f, status),
                evidence_ref=f.evidence_refs[0] if f.evidence_refs else None,
            )
        )
    rank = {s: i for i, s in enumerate(_ORDER)}
    items.sort(key=lambda it: (rank[it.status], it.req_id))
    counts = {s.value: sum(1 for it in items if it.status == s) for s in _ORDER}
    dropped = sorted(set(before) - {f.req_id for f in current.findings})
    summary = _summary(counts, items, dropped, current)
    run = RunMeta(
        run_id=run_id(),
        started_at=started,
        duration_ms=int((datetime.now(UTC) - started).total_seconds() * 1000),
        mode=current.run.mode,
        warnings=[f"{len(dropped)} prior requirement(s) not in the current report"]
        if dropped
        else [],
    )
    return BackCheckReport(
        backcheck_id=stable_id("bck", prior.report_id, current.report_id),
        prior_report_id=prior.report_id,
        new_report_id=current.report_id,
        items=items,
        counts=counts,
        stamp_recommendation=current.stamp_recommendation,
        summary=summary,
        run=run,
    )


def _summary(
    counts: dict[str, int],
    items: list[BackCheckItem],
    dropped: list[str],
    current: ComplianceReport,
) -> str:
    parts = [f"{n} {s.replace('_', ' ')}" for s, n in counts.items() if n]
    text = "Back-check: " + (", ".join(parts) if parts else "no requirements") + "."
    regressed = [it.req_id for it in items if it.status == BackCheckStatus.REGRESSED]
    if regressed:
        text += " Regressed: " + ", ".join(regressed) + "."
    if dropped:
        text += f" {len(dropped)} prior requirement(s) not re-checked."
    stamp = current.stamp_recommendation
    prov = " (provisional)" if current.stamp_provisional else ""
    text += (
        f" Recommended stamp {stamp.value} ({STAMP_LABELS[stamp]}){prov}; requires human approval."
    )
    return text
