"""ReviewDraft: stamp, comments and transmittal Markdown for a reviewer to approve (M9b-T2).

Public API:
    draft_review(report: ComplianceReport, reviewer_name: str | None = None,
                 *, package_id: str | None = None) -> ReviewDraft
        Deterministic templating only: every sentence comes from the report (verified
        quotes, rules, required text) or fixed wording. Comments are the report's
        reviewer_comments, or check.stamp.comments_for(findings) when it has none.
    transmittal_markdown(report, comments, reviewer_name=None, *, package_id=None) -> str
"""

from __future__ import annotations

from specproof.check.stamp import comments_for
from specproof.contracts import (
    STAMP_LABELS,
    ComplianceReport,
    ReviewDraft,
    ReviewerComment,
    SourceRef,
    Verdict,
)
from specproof.contracts.ids import stable_id

APPROVAL_LINE = (
    "**Draft for reviewer approval.** SpecProof recommends; a qualified person reviews, "
    "edits and applies the stamp."
)


def _refs(spec: SourceRef, ev: SourceRef | None) -> str:
    parts = []
    if spec.paragraph_id:
        parts.append(f"spec para {spec.paragraph_id}")
    if spec.page:
        parts.append(f"spec p.{spec.page}")
    if ev is not None and ev.page:
        parts.append(f"submittal p.{ev.page}")
    return "; ".join(parts) if parts else "no page reference"


def transmittal_markdown(
    report: ComplianceReport,
    comments: list[ReviewerComment],
    reviewer_name: str | None = None,
    *,
    package_id: str | None = None,
) -> str:
    """Render the transmittal as Markdown."""
    stamp = report.stamp_recommendation
    sub = report.submittal
    action = f"{stamp.value} - {STAMP_LABELS[stamp]}"
    if report.stamp_provisional:
        action += " (provisional: critical items still need a reviewer)"
    lines = [
        "# Submittal review transmittal (draft)",
        "",
        f"- **Project:** {report.project_id}",
        f"- **Package:** {package_id or 'not stated'}",
        f"- **Specification section:** {report.spec_section}",
        f"- **Submittal:** {sub.file_name}" + (" (synthetic)" if sub.synthetic else ""),
        f"- **Revision:** {sub.revision or 'not stated'}",
        f"- **Vendor (as stated):** {report.vendor_as_stated or 'not stated'}",
        f"- **Recommended action:** {action}",
        f"- **Stamp confidence:** {report.stamp_confidence:.2f}",
        f"- **Reviewer:** {reviewer_name or '(unassigned)'}",
        "",
        "## Summary",
        "",
        report.summary,
        "",
        "## Comments",
        "",
    ]
    if comments:
        for i, c in enumerate(comments, 1):
            lines.append(
                f"{i}. [{c.severity.value}] {c.text} ({_refs(c.spec_ref, c.evidence_ref)})"
            )
    else:
        lines.append("No exceptions taken.")
    review = [f for f in report.findings if f.verdict == Verdict.NEEDS_REVIEW]
    lines += ["", "## Needs reviewer decision", ""]
    if review:
        for f in review:
            flags = ", ".join(x for x in f.flags if not x.startswith("lean:")) or "undecided"
            lines.append(
                f"- {f.req_id} ({f.parameter}, {f.severity.value}): {f.required_text} "
                f"[{flags}] ({_refs(f.spec_ref, f.evidence_refs[0] if f.evidence_refs else None)})"
            )
    else:
        lines.append("None.")
    lines += ["", "## Disclaimers", ""]
    disclaimers = list(report.disclaimers) or [
        "Findings apply only to the cited document revision."
    ]
    lines += [f"- {d}" for d in disclaimers]
    lines += ["", "---", "", APPROVAL_LINE, ""]
    return "\n".join(lines)


def draft_review(
    report: ComplianceReport,
    reviewer_name: str | None = None,
    *,
    package_id: str | None = None,
) -> ReviewDraft:
    """Build the review draft (stamp label, comments, transmittal) from a report."""
    comments = list(report.reviewer_comments) or comments_for(report.findings, [])
    return ReviewDraft(
        draft_id=stable_id("drf", report.report_id, reviewer_name or ""),
        report_id=report.report_id,
        stamp=report.stamp_recommendation,
        stamp_label=STAMP_LABELS[report.stamp_recommendation],
        transmittal_markdown=transmittal_markdown(
            report, comments, reviewer_name, package_id=package_id
        ),
        comments=comments,
    )
