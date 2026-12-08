"""Shared bits for the report renderers: standard disclaimers, labels, small formatters."""

from __future__ import annotations

from specproof.contracts import ComplianceReport, Quantity, Verdict
from specproof.contracts.enums import STAMP_LABELS

VERDICT_ORDER = [
    Verdict.DEVIATES,
    Verdict.MISSING,
    Verdict.NEEDS_REVIEW,
    Verdict.COMPLIES,
    Verdict.NOT_APPLICABLE,
]
VERDICT_LABEL = {
    Verdict.COMPLIES: "Complies",
    Verdict.DEVIATES: "Deviates",
    Verdict.MISSING: "Missing",
    Verdict.NEEDS_REVIEW: "Needs review",
    Verdict.NOT_APPLICABLE: "Not applicable",
}
RECOMMENDATION_NOTE = (
    "SpecProof output is a recommendation, never a final approval. A qualified person must"
    " review the findings and apply the stamp."
)
SCOPE_NOTE = (
    "Findings apply only to the cited document revision(s); they are not a statement about the"
    " manufacturer's product line in general."
)
SYNTHETIC_NOTE = (
    "The submittal is a synthetic, team-generated sample document; names are fictional."
)


def stamp_label(report: ComplianceReport) -> str:
    return STAMP_LABELS[report.stamp_recommendation]


def all_disclaimers(report: ComplianceReport) -> list[str]:
    """Report disclaimers plus the standard ones, without duplicates, in a stable order."""
    out: list[str] = []
    std = [RECOMMENDATION_NOTE, SCOPE_NOTE]
    if report.submittal.synthetic:
        std.append(SYNTHETIC_NOTE)
    for d in [*report.disclaimers, *std]:
        if d not in out:
            out.append(d)
    return out


def qty(q: Quantity | None) -> str:
    """A quantity as written in the document (plus normalized value when it differs)."""
    if q is None:
        return ""
    text = q.text
    if q.norm_value is not None and q.norm_unit:
        norm = f"{q.norm_value:g}"
        if q.norm_value_max is not None:
            norm += f"–{q.norm_value_max:g}"
        norm += f" {q.norm_unit}"
        if norm not in text:
            text += f" (= {norm})"
    return text


def coverage_parts(report: ComplianceReport) -> list[tuple[Verdict, int]]:
    """(verdict, count) in display order, zero counts dropped."""
    by = report.coverage.by_verdict
    return [(v, int(by.get(v.value, 0))) for v in VERDICT_ORDER if by.get(v.value, 0)]
