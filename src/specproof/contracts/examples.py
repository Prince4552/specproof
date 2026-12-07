"""Illustrative, fully synthetic examples of every output contract.

Used by: docs, MCP stub tools (lane D builds against these before the engine exists),
schema tests and the README. Every name here is fictional and marked synthetic.
Never use these as eval data or as answers.
"""

from datetime import UTC, date, datetime

from specproof.contracts.enums import (
    BackCheckStatus,
    DecidedBy,
    DocRole,
    LLMMode,
    Op,
    Qualifier,
    QuantityKind,
    ReqCategory,
    ScopeClauseKind,
    SecurityFlagKind,
    Severity,
    Stamp,
    STAMP_LABELS,
    Verdict,
)
from specproof.contracts.models import (
    BackCheckItem,
    BackCheckReport,
    Candidate,
    ComplianceReport,
    Coverage,
    DocumentInfo,
    EquivalentsReport,
    Evidence,
    ExcludedCandidate,
    Finding,
    MatrixCell,
    MatrixRow,
    ProductAttribute,
    Quantity,
    Requirement,
    RequirementSet,
    ReviewDraft,
    ReviewerComment,
    RunMeta,
    ScheduleImpact,
    ScopeClause,
    SecurityFlag,
    ServerInfo,
    SourceRef,
    UnknownItem,
    VariantContext,
    VendorColumn,
    VendorMatrix,
)

_T0 = datetime(2026, 12, 8, 9, 30, tzinfo=UTC)
_SPEC_SHA = "a1" * 32
_SUB_SHA = "b2" * 32
_SUB2_SHA = "c3" * 32
_CAT_SHA = "d4" * 32

SPEC_DOC = DocumentInfo(
    doc_id=f"doc_{_SPEC_SHA[:16]}",
    sha256=_SPEC_SHA,
    file_name="EXAMPLE-SPEC-26-23-00.pdf",
    role=DocRole.SPEC,
    pages=12,
    title="Example spec section 26 23 00 (illustrative)",
    synthetic=True,
)
SUBMITTAL_DOC = DocumentInfo(
    doc_id=f"doc_{_SUB_SHA[:16]}",
    sha256=_SUB_SHA,
    file_name="EXAMPLE-VENDOR-A-SWGR-SUBMITTAL-R0.pdf",
    role=DocRole.SUBMITTAL,
    pages=18,
    manufacturer="Example Vendor A (synthetic)",
    revision="R0",
    synthetic=True,
)
RESUBMITTAL_DOC = SUBMITTAL_DOC.model_copy(
    update={
        "doc_id": f"doc_{_SUB2_SHA[:16]}",
        "sha256": _SUB2_SHA,
        "file_name": "EXAMPLE-VENDOR-A-SWGR-SUBMITTAL-R1.pdf",
        "revision": "R1",
    }
)
CATALOG_DOC = DocumentInfo(
    doc_id=f"doc_{_CAT_SHA[:16]}",
    sha256=_CAT_SHA,
    file_name="EXAMPLE-MFR-B-LVSG-CATALOG.pdf",
    role=DocRole.CATALOG,
    pages=40,
    manufacturer="Example Manufacturer B (synthetic)",
    product_family="Example Series X (synthetic)",
    synthetic=True,
)


def example_run(mode: LLMMode = LLMMode.REPLAY, cost: float = 0.21) -> RunMeta:
    return RunMeta(
        run_id="run_20261208T093000Z_abc123",
        started_at=_T0,
        duration_ms=41_250,
        mode=mode,
        models=["claude-sonnet-5-5", "claude-haiku-5-5"],
        llm_calls=9,
        input_tokens=61_400,
        output_tokens=7_900,
        cache_read_tokens=38_000,
        replay_hits=9 if mode == LLMMode.REPLAY else 0,
        cost_usd=cost,
        prompt_versions={"check.extract": "1.0", "check.judge": "1.0"},
    )


SPEC_REF = SourceRef(
    doc_id=SPEC_DOC.doc_id,
    file_name=SPEC_DOC.file_name,
    page=5,
    paragraph_id="2.2.1",
    quote="Switchgear shall be rated for 100 kA short-circuit withstand at 480 V.",
    bbox=[72.0, 410.2, 540.0, 436.8],
    match_score=100.0,
)
EVIDENCE_REF = SourceRef(
    doc_id=SUBMITTAL_DOC.doc_id,
    file_name=SUBMITTAL_DOC.file_name,
    page=4,
    quote="Short-circuit withstand rating: 65 kA, 480 V",
    bbox=[90.5, 300.0, 380.2, 314.6],
    match_score=100.0,
)

REQ_SCCR = Requirement(
    req_id="262300/2.2.1#1",
    spec_section="26 23 00",
    paragraph_id="2.2.1",
    text="Short-circuit withstand rating of at least 100 kA at 480 V.",
    category=ReqCategory.ELECTRICAL_RATING,
    parameter="short_circuit_withstand_ka",
    op=Op.GE,
    target=Quantity(
        text="100 kA",
        value=100,
        unit="kA",
        norm_value=100,
        norm_unit="kA",
        kind=QuantityKind.CURRENT,
        qualifier=Qualifier.MIN,
    ),
    severity=Severity.CRITICAL,
    source=SPEC_REF,
)


def example_requirement_set() -> RequirementSet:
    return RequirementSet(
        reqset_id="rqs_0f1e2d3c4b5a6978",
        project_id="alpha",
        spec_section="26 23 00",
        spec_title="Low-Voltage Switchgear (illustrative)",
        equipment_class="lv_switchgear",
        spec_doc=SPEC_DOC,
        requirements=[REQ_SCCR],
        paragraphs_scanned=48,
        dropped_unverified=1,
        run=example_run(cost=0.12),
    )


FINDING_SCCR = Finding(
    finding_id="fnd_5a5a5a5a5a5a5a5a",
    req_id=REQ_SCCR.req_id,
    parameter=REQ_SCCR.parameter,
    verdict=Verdict.DEVIATES,
    severity=Severity.CRITICAL,
    decided_by=DecidedBy.RULE,
    confidence=0.97,
    confidence_factors={"quote": 1.0, "unit": 1.0, "condition": 1.0, "variant": 0.98},
    required_text="≥ 100 kA at 480 V",
    required=REQ_SCCR.target,
    provided=[
        ProductAttribute(
            parameter="short_circuit_withstand_ka",
            value=Quantity(
                text="65 kA",
                value=65,
                unit="kA",
                norm_value=65,
                norm_unit="kA",
                kind=QuantityKind.CURRENT,
                qualifier=Qualifier.EXACT,
            ),
            source=EVIDENCE_REF,
            extraction_confidence=0.95,
        )
    ],
    spec_ref=SPEC_REF,
    evidence_refs=[EVIDENCE_REF],
    rule="ge(provided=65 kA, required=100 kA) -> False",
    rationale="Submitted withstand rating (65 kA) is below the required 100 kA.",
    reviewer_comment=(
        "Para 2.2.1 requires a 100 kA short-circuit withstand rating at 480 V. "
        "Submittal p.4 states 65 kA. Provide equipment rated 100 kA or a fault study "
        "accepted by the Engineer."
    ),
)


def example_compliance_report() -> ComplianceReport:
    return ComplianceReport(
        report_id="rpt_1234abcd5678ef90",
        project_id="alpha",
        reqset_id="rqs_0f1e2d3c4b5a6978",
        spec_section="26 23 00",
        submittal=SUBMITTAL_DOC,
        vendor_as_stated="Example Vendor A (synthetic)",
        variant=VariantContext(resolved_variant="4000 A main, 480Y/277 V", method="cover_sheet"),
        stamp_recommendation=Stamp.C,
        stamp_provisional=False,
        stamp_confidence=0.97,
        summary="1 critical deviation (short-circuit withstand). Recommend Revise and resubmit.",
        coverage=Coverage(
            requirements_total=1,
            findings_total=1,
            by_verdict={Verdict.DEVIATES.value: 1},
            auto_decided=1,
            needs_review=0,
        ),
        findings=[FINDING_SCCR],
        reviewer_comments=[
            ReviewerComment(
                comment_id="cmt_01",
                req_id=REQ_SCCR.req_id,
                severity=Severity.CRITICAL,
                text=FINDING_SCCR.reviewer_comment or "",
                spec_ref=SPEC_REF,
                evidence_ref=EVIDENCE_REF,
            )
        ],
        schedule_impact=ScheduleImpact(
            expected_resubmittal_cycles=1,
            projected_approval_date=date(2027, 1, 12),
            projected_delivery_date=date(2027, 11, 16),
            float_days=29,
            misses_order_by=False,
            at_risk=False,
            assumptions=[
                "Submitted 2026-12-08 (project context).",
                "Review cycle 14 days; resubmittal prep 7 days (project defaults).",
                "Quoted lead time 42 weeks after approval (project context); shipping 7 days.",
            ],
        ),
        security_flags=[
            SecurityFlag(
                kind=SecurityFlagKind.HIDDEN_TEXT,
                detail="White text on p.17 addressed to automated reviewers; ignored.",
            )
        ],
        disclaimers=["Synthetic example for documentation only."],
        run=example_run(),
    )


def example_backcheck_report() -> BackCheckReport:
    return BackCheckReport(
        backcheck_id="bck_77aa88bb99cc00dd",
        prior_report_id="rpt_1234abcd5678ef90",
        new_report_id="rpt_2234abcd5678ef91",
        items=[
            BackCheckItem(
                req_id=REQ_SCCR.req_id,
                parameter=REQ_SCCR.parameter,
                prior_verdict=Verdict.DEVIATES,
                new_verdict=Verdict.COMPLIES,
                status=BackCheckStatus.RESOLVED,
                note="R1 states 100 kA withstand at 480 V.",
            )
        ],
        counts={BackCheckStatus.RESOLVED.value: 1},
        stamp_recommendation=Stamp.A,
        summary="All prior comments resolved; no regressions.",
        run=example_run(cost=0.18),
    )


def example_equivalents_report() -> EquivalentsReport:
    return EquivalentsReport(
        equiv_id="eqv_0a0b0c0d0e0f1011",
        reqset_id="rqs_0f1e2d3c4b5a6978",
        basis_of_design="Example Vendor A (synthetic)",
        constraints={"need_on_site_date": "2027-12-15"},
        candidates=[
            Candidate(
                candidate_id="cnd_01",
                rank=1,
                manufacturer="Example Manufacturer B (synthetic)",
                product_family="Example Series X (synthetic)",
                variant="100 kA, 4000 A",
                source_docs=[CATALOG_DOC],
                report_id="rpt_3334abcd5678ef92",
                counts={Verdict.COMPLIES.value: 1},
                blocking=[],
                unknowns=[
                    UnknownItem(
                        req_id="262300/2.3.4#1",
                        parameter="seismic_certification",
                        ask_vendor="Confirm seismic certification level for the proposed lineup.",
                    )
                ],
                fit_score=0.92,
                confidence=0.88,
                why_matches=["Rated 100 kA at 480 V (catalog p.12)."],
                why_falls_short=["Seismic certification not stated in the catalog."],
            )
        ],
        excluded=[
            ExcludedCandidate(
                manufacturer="Example Manufacturer C (synthetic)",
                product_family="Example Series Y (synthetic)",
                reason="Maximum withstand 65 kA (critical).",
            )
        ],
        search_scope="Local catalog: 1 document from 1 manufacturer. Not a market-wide search.",
        substitution_request_markdown="# Substitution request (draft)\n\n…",
        run=example_run(cost=0.44),
    )


def example_vendor_matrix() -> VendorMatrix:
    return VendorMatrix(
        matrix_id="vmx_abcdefabcdef0001",
        reqset_id="rqs_0f1e2d3c4b5a6978",
        vendors=[
            VendorColumn(
                vendor_label="Vendor A",
                doc=SUBMITTAL_DOC,
                report_id="rpt_1234abcd5678ef90",
                counts={Verdict.DEVIATES.value: 1},
                blocking=1,
                unknown_critical=0,
            )
        ],
        rows=[
            MatrixRow(
                req_id=REQ_SCCR.req_id,
                parameter=REQ_SCCR.parameter,
                severity=Severity.CRITICAL,
                cells=[
                    MatrixCell(
                        vendor_label="Vendor A",
                        verdict=Verdict.DEVIATES,
                        confidence=0.97,
                        finding_id=FINDING_SCCR.finding_id,
                    )
                ],
            )
        ],
        scope_clauses=[
            ScopeClause(
                vendor_label="Vendor A",
                kind=ScopeClauseKind.EXCLUSION,
                source=EVIDENCE_REF.model_copy(
                    update={"page": 2, "quote": "Factory witness testing is excluded."}
                ),
                related_req_ids=["262300/1.6.2#1"],
                note="Spec requires factory witness testing; proposal excludes it.",
            )
        ],
        summary="Vendor A: 1 critical deviation, 1 scope exclusion.",
        run=example_run(cost=0.52),
    )


def example_review_draft() -> ReviewDraft:
    report = example_compliance_report()
    return ReviewDraft(
        draft_id="drf_00aa11bb22cc33dd",
        report_id=report.report_id,
        stamp=Stamp.C,
        stamp_label=STAMP_LABELS[Stamp.C],
        transmittal_markdown="## Submittal review (draft)\n\nAction: C — Revise and resubmit\n…",
        comments=report.reviewer_comments,
    )


def example_evidence() -> Evidence:
    return Evidence(source=EVIDENCE_REF, page_text_excerpt="… Short-circuit withstand rating: 65 kA …")


def example_server_info() -> ServerInfo:
    return ServerInfo(
        version="0.1.0",
        schema_version="1.0",
        mode=LLMMode.REPLAY,
        models={"extract_strong": "claude-sonnet-5-5", "extract_fast": "claude-haiku-5-5"},
        catalog_documents=0,
        tools=[
            "extract_requirements",
            "check_submittal",
            "backcheck_submittal",
            "find_equivalents",
            "compare_vendors",
            "draft_review",
            "get_evidence",
            "get_report",
            "ingest_document",
            "server_info",
        ],
    )


ALL_EXAMPLES = {
    "RequirementSet": example_requirement_set,
    "ComplianceReport": example_compliance_report,
    "BackCheckReport": example_backcheck_report,
    "EquivalentsReport": example_equivalents_report,
    "VendorMatrix": example_vendor_matrix,
    "ReviewDraft": example_review_draft,
    "Evidence": example_evidence,
    "ServerInfo": example_server_info,
}
