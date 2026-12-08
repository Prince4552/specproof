"""BackCheck and ReviewDraft (M9b-T1, T2), on hand-built R0/R1 reports."""

from __future__ import annotations

from check_helpers import finding

from specproof.backcheck.pipeline import backcheck, status_for
from specproof.check.stamp import stamp_for
from specproof.contracts import (
    BackCheckStatus,
    ComplianceReport,
    Coverage,
    Finding,
    Stamp,
    Verdict,
)
from specproof.contracts.examples import RESUBMITTAL_DOC, example_compliance_report
from specproof.review.draft import APPROVAL_LINE, draft_review

V = Verdict
S = BackCheckStatus


def _report(rid: str, findings: list[Finding]) -> ComplianceReport:
    base = example_compliance_report()
    stamp, prov, conf = stamp_for(findings, [])
    by: dict[str, int] = {}
    for f in findings:
        by[f.verdict.value] = by.get(f.verdict.value, 0) + 1
    return base.model_copy(
        update={
            "report_id": rid,
            "findings": findings,
            "reviewer_comments": [],
            "stamp_recommendation": stamp,
            "stamp_provisional": prov,
            "stamp_confidence": conf,
            "coverage": Coverage(
                requirements_total=len(findings),
                findings_total=len(findings),
                by_verdict=by,
                auto_decided=sum(1 for f in findings if f.verdict != V.NEEDS_REVIEW),
                needs_review=by.get("needs_review", 0),
            ),
        }
    )


def test_status_table() -> None:
    assert status_for(None, V.COMPLIES) == S.NEW
    assert status_for(V.DEVIATES, V.COMPLIES) == S.RESOLVED
    assert status_for(V.MISSING, V.DEVIATES) == S.UNRESOLVED
    assert status_for(V.COMPLIES, V.DEVIATES) == S.REGRESSED
    assert status_for(V.COMPLIES, V.MISSING) == S.REGRESSED
    assert status_for(V.COMPLIES, V.COMPLIES) == S.STILL_OK
    assert status_for(V.DEVIATES, V.NEEDS_REVIEW) == S.NOW_NEEDS_REVIEW
    assert status_for(V.NEEDS_REVIEW, V.COMPLIES) == S.RESOLVED


def test_r0_r1_backcheck() -> None:
    r0 = _report(
        "rpt_r0",
        [
            finding(1, V.DEVIATES),
            finding(2, V.MISSING),
            finding(3, V.COMPLIES),
            finding(4, V.COMPLIES),
        ],
    )
    r1 = _report(
        "rpt_r1",
        [
            finding(1, V.COMPLIES),
            finding(2, V.MISSING),
            finding(3, V.DEVIATES),
            finding(4, V.COMPLIES),
            finding(5, V.COMPLIES),
        ],
    )
    bc = backcheck(r0, r1)
    by = {it.req_id.split("#")[1]: it.status for it in bc.items}
    assert by == {
        "1": S.RESOLVED,
        "2": S.UNRESOLVED,
        "3": S.REGRESSED,
        "4": S.STILL_OK,
        "5": S.NEW,
    }
    assert bc.items[0].status == S.REGRESSED  # regressions first
    assert bc.counts["resolved"] == 1 and bc.counts["regressed"] == 1
    assert bc.stamp_recommendation == r1.stamp_recommendation == Stamp.C
    assert "Regressed: 269901/2.1.1#3" in bc.summary
    assert bc.requires_human_approval
    assert bc.backcheck_id == backcheck(r0, r1).backcheck_id
    assert bc.prior_report_id == "rpt_r0" and bc.new_report_id == "rpt_r1"


def test_draft_review_transmittal() -> None:
    rpt = _report(
        "rpt_r1",
        [
            finding(1, V.DEVIATES),
            finding(2, V.NEEDS_REVIEW, flags=["typical_value"]),
            finding(3, V.COMPLIES),
        ],
    ).model_copy(update={"submittal": RESUBMITTAL_DOC})
    d = draft_review(rpt, "J. Reviewer", package_id="SWGR-480")
    assert d.stamp == Stamp.C and d.stamp_label == "Revise and resubmit"
    md = d.transmittal_markdown
    for needle in (
        "**Project:** alpha",
        "**Package:** SWGR-480",
        "**Specification section:** 26 23 00",
        "Revise and resubmit",
        "provisional",
        "1. [critical]",
        "spec para 2.1.1; spec p.3; submittal p.4",
        "## Needs reviewer decision",
        "typical_value",
        "## Disclaimers",
        APPROVAL_LINE,
        "J. Reviewer",
    ):
        assert needle in md, needle
    assert len(d.comments) == 2 and d.requires_human_approval
    assert draft_review(rpt, "J. Reviewer", package_id="SWGR-480") == d


def test_draft_review_uses_existing_comments() -> None:
    rpt = example_compliance_report()
    d = draft_review(rpt)
    assert d.comments == rpt.reviewer_comments
    assert "Para 2.2.1 requires" in d.transmittal_markdown
    assert "(unassigned)" in d.transmittal_markdown
